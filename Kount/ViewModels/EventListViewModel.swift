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

    init(modelContext: ModelContext) {
        self.modelContext = modelContext
        self.store = EventStore(modelContext: modelContext)
        loadEvents()
    }

    func loadEvents() {
        events = store.fetchAllEvents()
    }

    var pinnedEventID: UUID? { LiveActivityManager.shared.pinnedEventID }

    func increment(_ event: TrackedEvent) {
        store.addOccurrence(to: event)
        UIImpactFeedbackGenerator(style: .medium).impactOccurred()
        WidgetCenter.shared.reloadAllTimelines()
        LiveActivityManager.shared.update(for: event)
        loadEvents()
    }

    func removeLastOccurrence(from event: TrackedEvent) {
        store.removeLastOccurrence(from: event)
        UIImpactFeedbackGenerator(style: .light).impactOccurred()
        WidgetCenter.shared.reloadAllTimelines()
        LiveActivityManager.shared.update(for: event)
        loadEvents()
    }

    func deleteEvent(_ event: TrackedEvent) {
        if pinnedEventID == event.id {
            LiveActivityManager.shared.unpin()
        }
        store.deleteEvent(event)
        WidgetCenter.shared.reloadAllTimelines()
        loadEvents()
    }

    func togglePin(_ event: TrackedEvent) {
        if pinnedEventID == event.id {
            LiveActivityManager.shared.unpin()
        } else {
            LiveActivityManager.shared.pin(event: event)
        }
        loadEvents()
    }

    func moveEvents(from source: IndexSet, to destination: Int) {
        var reordered = events
        reordered.move(fromOffsets: source, toOffset: destination)
        store.reorderEvents(reordered)
        events = reordered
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
                occurrences: event.occurrences.map(\.timestamp).sorted()
            )
        }
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        return try? encoder.encode(exportData)
    }
}
