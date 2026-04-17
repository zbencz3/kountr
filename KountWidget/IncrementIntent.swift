import ActivityKit
import AppIntents
import SwiftData
import WidgetKit

struct IncrementEventIntent: AppIntent {
    static let title: LocalizedStringResource = "Increment Counter"
    static let description: IntentDescription = "Add one to an event counter"

    @Parameter(title: "Event ID")
    var eventID: String

    init() {}

    init(eventID: String) {
        self.eventID = eventID
    }

    func perform() async throws -> some IntentResult {
        guard let uuid = UUID(uuidString: eventID) else { return .result() }

        let container = try SharedModelContainer.create(cloudKit: false)
        let context = ModelContext(container)

        let descriptor = FetchDescriptor<TrackedEvent>(
            predicate: #Predicate { $0.id == uuid }
        )
        guard let event = try context.fetch(descriptor).first else { return .result() }

        let occurrence = Occurrence(event: event)
        event.occurrences.append(occurrence)
        try context.save()

        WidgetCenter.shared.reloadAllTimelines()
        await updateLiveActivityIfPinned(for: event)
        return .result()
    }

    private func updateLiveActivityIfPinned(for event: TrackedEvent) async {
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
