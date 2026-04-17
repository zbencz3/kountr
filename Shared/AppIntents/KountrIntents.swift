import ActivityKit
import AppIntents
import Foundation
import SwiftData
import WidgetKit

// MARK: - Shared helpers

enum IntentStore {
    static func openContext() throws -> ModelContext {
        let container = try SharedModelContainer.create(cloudKit: false)
        return ModelContext(container)
    }

    static func fetchEvent(id: UUID, in context: ModelContext) throws -> TrackedEvent? {
        let descriptor = FetchDescriptor<TrackedEvent>(predicate: #Predicate { $0.id == id })
        return try context.fetch(descriptor).first
    }

    static func updateLiveActivityIfPinned(for event: TrackedEvent) async {
        guard PinnedEventStore.load() == event.id else { return }
        let state = KountrActivityAttributes.ContentState(
            count: event.totalCount,
            lastIncrementedAt: event.lastOccurrence ?? Date()
        )
        for activity in Activity<KountrActivityAttributes>.activities
        where activity.attributes.eventID == event.id {
            await activity.update(.init(state: state, staleDate: nil))
        }
    }
}

// MARK: - Increment

struct IncrementEventIntent: AppIntent {
    static let title: LocalizedStringResource = "Increment Counter"
    static let description = IntentDescription("Add one to an event counter.")

    @Parameter(title: "Event")
    var event: EventEntity

    // Legacy string path (widgets instantiate via string ID)
    @Parameter(title: "Event ID")
    var eventID: String?

    init() {}

    init(event: EventEntity) {
        self.event = event
    }

    init(eventID: String) {
        self.eventID = eventID
    }

    func perform() async throws -> some IntentResult & ProvidesDialog {
        let context = try IntentStore.openContext()
        let id = try resolveID()
        guard let event = try IntentStore.fetchEvent(id: id, in: context) else {
            return .result(dialog: "That event no longer exists.")
        }
        let occurrence = Occurrence(event: event)
        event.occurrences.append(occurrence)
        try context.save()
        WidgetCenter.shared.reloadAllTimelines()
        await IntentStore.updateLiveActivityIfPinned(for: event)
        return .result(dialog: "\(event.name) is now at \(event.totalCount).")
    }

    private func resolveID() throws -> UUID {
        if let raw = eventID, let uuid = UUID(uuidString: raw) { return uuid }
        return event.id
    }
}

// MARK: - Decrement

struct DecrementEventIntent: AppIntent {
    static let title: LocalizedStringResource = "Decrement Counter"
    static let description = IntentDescription("Remove the most recent occurrence from an event.")

    @Parameter(title: "Event")
    var event: EventEntity

    init() {}

    init(event: EventEntity) {
        self.event = event
    }

    func perform() async throws -> some IntentResult & ProvidesDialog {
        let context = try IntentStore.openContext()
        guard let tracked = try IntentStore.fetchEvent(id: event.id, in: context) else {
            return .result(dialog: "That event no longer exists.")
        }
        guard let last = tracked.occurrences.sorted(by: { $0.timestamp > $1.timestamp }).first else {
            return .result(dialog: "\(tracked.name) has no occurrences to remove.")
        }
        tracked.occurrences.removeAll { $0.id == last.id }
        context.delete(last)
        try context.save()
        WidgetCenter.shared.reloadAllTimelines()
        await IntentStore.updateLiveActivityIfPinned(for: tracked)
        return .result(dialog: "\(tracked.name) is now at \(tracked.totalCount).")
    }
}

// MARK: - Get count

struct GetCountIntent: AppIntent {
    static let title: LocalizedStringResource = "Get Count"
    static let description = IntentDescription("Return the current total for an event.")

    @Parameter(title: "Event")
    var event: EventEntity

    init() {}

    init(event: EventEntity) {
        self.event = event
    }

    func perform() async throws -> some IntentResult & ReturnsValue<Int> & ProvidesDialog {
        let context = try IntentStore.openContext()
        guard let tracked = try IntentStore.fetchEvent(id: event.id, in: context) else {
            return .result(value: 0, dialog: "That event no longer exists.")
        }
        return .result(value: tracked.totalCount, dialog: "\(tracked.name): \(tracked.totalCount).")
    }
}

// MARK: - Get stats

struct GetStatsIntent: AppIntent {
    static let title: LocalizedStringResource = "Get Event Stats"
    static let description = IntentDescription("Return total, today count, and current streak for an event.")

    @Parameter(title: "Event")
    var event: EventEntity

    init() {}

    init(event: EventEntity) {
        self.event = event
    }

    func perform() async throws -> some IntentResult & ProvidesDialog {
        let context = try IntentStore.openContext()
        guard let tracked = try IntentStore.fetchEvent(id: event.id, in: context) else {
            return .result(dialog: "That event no longer exists.")
        }
        let calendar = Calendar.current
        let today = calendar.startOfDay(for: Date())
        let todayCount = tracked.occurrences.filter { calendar.isDate($0.timestamp, inSameDayAs: today) }.count
        let streak = currentStreak(for: tracked, calendar: calendar)
        return .result(dialog: "\(tracked.name): \(tracked.totalCount) total, \(todayCount) today, \(streak) day streak.")
    }

    private func currentStreak(for event: TrackedEvent, calendar: Calendar) -> Int {
        let days = Set(event.occurrences.map { calendar.startOfDay(for: $0.timestamp) }).sorted(by: >)
        guard !days.isEmpty else { return 0 }
        let today = calendar.startOfDay(for: Date())
        guard days.first == today || days.first == calendar.date(byAdding: .day, value: -1, to: today) else { return 0 }
        var streak = 1
        for i in 1..<days.count {
            let expected = calendar.date(byAdding: .day, value: -1, to: days[i - 1])!
            if calendar.isDate(days[i], inSameDayAs: expected) { streak += 1 } else { break }
        }
        return streak
    }
}

// MARK: - Create event

struct CreateEventIntent: AppIntent {
    static let title: LocalizedStringResource = "Create Event"
    static let description = IntentDescription("Create a new event to track.")

    @Parameter(title: "Name")
    var name: String

    @Parameter(title: "Subtitle")
    var subtitle: String?

    init() {}

    init(name: String, subtitle: String? = nil) {
        self.name = name
        self.subtitle = subtitle
    }

    func perform() async throws -> some IntentResult & ReturnsValue<EventEntity> & ProvidesDialog {
        let context = try IntentStore.openContext()
        let descriptor = FetchDescriptor<TrackedEvent>(sortBy: [SortDescriptor(\.sortOrder)])
        let existing = try context.fetch(descriptor)
        let maxOrder = existing.map(\.sortOrder).max() ?? -1
        let event = TrackedEvent(name: name, subtitle: subtitle, sortOrder: maxOrder + 1)
        context.insert(event)
        try context.save()
        WidgetCenter.shared.reloadAllTimelines()
        return .result(value: EventEntity(from: event), dialog: "Created \(event.name).")
    }
}
