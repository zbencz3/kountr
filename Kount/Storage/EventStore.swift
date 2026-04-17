import Foundation
import SwiftData

struct EventStore {
    let modelContext: ModelContext

    // MARK: - Events

    func fetchAllEvents() -> [TrackedEvent] {
        let descriptor = FetchDescriptor<TrackedEvent>(
            sortBy: [SortDescriptor(\.sortOrder)]
        )
        return (try? modelContext.fetch(descriptor)) ?? []
    }

    @discardableResult
    func createEvent(name: String, subtitle: String?, iconName: String, colorHex: String) -> TrackedEvent {
        let maxOrder = fetchAllEvents().map(\.sortOrder).max() ?? -1
        let event = TrackedEvent(
            name: name,
            subtitle: subtitle,
            iconName: iconName,
            colorHex: colorHex,
            sortOrder: maxOrder + 1
        )
        modelContext.insert(event)
        try? modelContext.save()
        return event
    }

    func updateEvent(_ event: TrackedEvent, name: String, subtitle: String?, iconName: String, colorHex: String) {
        event.name = name
        event.subtitle = subtitle
        event.iconName = iconName
        event.colorHex = colorHex
        try? modelContext.save()
    }

    func deleteEvent(_ event: TrackedEvent) {
        modelContext.delete(event)
        try? modelContext.save()
    }

    func reorderEvents(_ events: [TrackedEvent]) {
        for (index, event) in events.enumerated() {
            event.sortOrder = index
        }
        try? modelContext.save()
    }

    // MARK: - Occurrences

    @discardableResult
    func addOccurrence(to event: TrackedEvent) -> Occurrence {
        let occurrence = Occurrence(event: event)
        event.occurrences.append(occurrence)
        try? modelContext.save()
        return occurrence
    }

    func removeLastOccurrence(from event: TrackedEvent) {
        guard let last = event.occurrences.sorted(by: { $0.timestamp > $1.timestamp }).first else { return }
        event.occurrences.removeAll { $0.id == last.id }
        modelContext.delete(last)
        try? modelContext.save()
    }

    func deleteOccurrence(_ occurrence: Occurrence) {
        if let event = occurrence.event {
            event.occurrences.removeAll { $0.id == occurrence.id }
        }
        modelContext.delete(occurrence)
        try? modelContext.save()
    }
}
