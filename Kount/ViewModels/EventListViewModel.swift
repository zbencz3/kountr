import Foundation
import SwiftData
import UIKit
import WidgetKit

@MainActor
@Observable
final class EventListViewModel {
    private let modelContext: ModelContext
    private var store: EventStore

    var events: [TrackedEvent] = []
    private(set) var occurrenceCounts: [UUID: Int] = [:]
    private(set) var lastOccurrenceByEvent: [UUID: Date] = [:]

    private let haptics: Haptics

    init(modelContext: ModelContext, haptics: Haptics = Haptics()) {
        self.modelContext = modelContext
        self.haptics = haptics
        self.store = EventStore(modelContext: modelContext)
        loadEvents()
    }

    func loadEvents() {
        events = store.fetchAllEvents()
        recomputeCounts()
    }

    private func recomputeCounts() {
        let descriptor = FetchDescriptor<Occurrence>()
        guard let all = try? modelContext.fetch(descriptor) else {
            occurrenceCounts = [:]
            lastOccurrenceByEvent = [:]
            return
        }
        var counts: [UUID: Int] = [:]
        var lasts: [UUID: Date] = [:]
        for occ in all {
            guard let id = occ.event?.id else { continue }
            counts[id, default: 0] += 1
            if let current = lasts[id] {
                if occ.timestamp > current { lasts[id] = occ.timestamp }
            } else {
                lasts[id] = occ.timestamp
            }
        }
        occurrenceCounts = counts
        lastOccurrenceByEvent = lasts
    }

    func totalCount(for event: TrackedEvent) -> Int {
        occurrenceCounts[event.id] ?? event.totalCount
    }

    func lastOccurrence(for event: TrackedEvent) -> Date? {
        lastOccurrenceByEvent[event.id] ?? event.lastOccurrence
    }

    var pinnedEventID: UUID? { events.first(where: { $0.isPinned })?.id }

    func increment(_ event: TrackedEvent) {
        store.addOccurrence(to: event)
        haptics.impact(.medium)
        WidgetCenter.shared.reloadAllTimelines()
        LiveActivityManager.shared.update(for: event)
        loadEvents()
    }

    func removeLastOccurrence(from event: TrackedEvent) {
        store.removeLastOccurrence(from: event)
        haptics.impact(.light)
        WidgetCenter.shared.reloadAllTimelines()
        LiveActivityManager.shared.update(for: event)
        loadEvents()
    }

    func deleteEvent(_ event: TrackedEvent) {
        let wasPinned = event.isPinned
        store.deleteEvent(event)
        WidgetCenter.shared.reloadAllTimelines()
        if wasPinned {
            Task { await LiveActivityManager.shared.unpin(event: event, in: modelContext) }
        }
        loadEvents()
    }

    func togglePin(_ event: TrackedEvent) async {
        if event.isPinned {
            await LiveActivityManager.shared.unpin(event: event, in: modelContext)
        } else {
            await LiveActivityManager.shared.pin(event: event, in: modelContext)
        }
        loadEvents()
    }

    func moveEvents(from source: IndexSet, to destination: Int) {
        var reordered = events
        reordered.move(fromOffsets: source, toOffset: destination)
        store.reorderEvents(reordered)
        events = reordered
    }

    func exportCSV() -> Data {
        CSVService.export(events: events)
    }

    @discardableResult
    func importCSV(data: Data) throws -> Int {
        let parsed = try CSVService.import(data: data)
        var existingByName: [String: TrackedEvent] = Dictionary(uniqueKeysWithValues: events.map { ($0.name, $0) })
        var created = 0

        for item in parsed {
            let event: TrackedEvent
            if let existing = existingByName[item.name] {
                event = existing
                if let subtitle = item.subtitle, event.subtitle == nil { event.subtitle = subtitle }
                if let icon = item.iconName { event.iconName = icon }
                if let color = item.colorHex { event.colorHex = color }
            } else {
                event = store.createEvent(
                    name: item.name,
                    subtitle: item.subtitle,
                    iconName: item.iconName ?? "circle.fill",
                    colorHex: item.colorHex ?? "#34C759"
                )
                existingByName[item.name] = event
                created += 1
            }
            let existingTimestamps = Set(event.occurrenceList.map(\.timestamp))
            for ts in item.timestamps where !existingTimestamps.contains(ts) {
                let occurrence = Occurrence(timestamp: ts, event: event)
                event.appendOccurrence(occurrence)
            }
        }
        try modelContext.save()
        WidgetCenter.shared.reloadAllTimelines()
        loadEvents()
        return created
    }

    func exportJSON() -> Data? {
        struct ExportEvent: Codable {
            let name: String
            let subtitle: String?
            let iconName: String
            let colorHex: String
            let createdAt: Date
            let occurrences: [Date]
        }
        let exportData = events.map { event in
            ExportEvent(
                name: event.name,
                subtitle: event.subtitle,
                iconName: event.iconName,
                colorHex: event.colorHex,
                createdAt: event.createdAt,
                occurrences: event.occurrenceList.map(\.timestamp).sorted()
            )
        }
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        return try? encoder.encode(exportData)
    }
}
