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
    func createEvent(name: String, subtitle: String?, details: String? = nil, iconName: String, colorHex: String) -> TrackedEvent {
        let maxOrder = fetchAllEvents().map(\.sortOrder).max() ?? -1
        let event = TrackedEvent(
            name: name,
            subtitle: subtitle,
            details: details,
            iconName: iconName,
            colorHex: colorHex,
            sortOrder: maxOrder + 1
        )
        modelContext.insert(event)
        save(context: "createEvent")
        return event
    }

    func updateEvent(_ event: TrackedEvent, name: String, subtitle: String?, details: String? = nil, iconName: String, colorHex: String) {
        event.name = name
        event.subtitle = subtitle
        event.details = details
        event.iconName = iconName
        event.colorHex = colorHex
        save(context: "updateEvent")
    }

    func deleteEvent(_ event: TrackedEvent) {
        modelContext.delete(event)
        save(context: "deleteEvent")
    }

    func reorderEvents(_ events: [TrackedEvent]) {
        for (index, event) in events.enumerated() {
            event.sortOrder = index
        }
        save(context: "reorderEvents")
    }

    private func save(context label: String) {
        do {
            try modelContext.save()
        } catch {
            print("[EventStore] save failed (\(label)): \(error)")
        }
    }

    // MARK: - Occurrences

    @discardableResult
    func addOccurrence(to event: TrackedEvent) -> Occurrence {
        let occurrence = Occurrence(event: event)
        event.appendOccurrence(occurrence)
        save(context: #function)
        return occurrence
    }

    func removeLastOccurrence(from event: TrackedEvent) {
        guard let last = event.occurrenceList.sorted(by: { $0.timestamp > $1.timestamp }).first else { return }
        event.removeOccurrence(id: last.id)
        modelContext.delete(last)
        save(context: #function)
    }

    func deleteOccurrence(_ occurrence: Occurrence) {
        occurrence.event?.removeOccurrence(id: occurrence.id)
        modelContext.delete(occurrence)
        save(context: #function)
    }
}
