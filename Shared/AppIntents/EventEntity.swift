import AppIntents
import Foundation
import SwiftData

struct EventEntity: AppEntity, Identifiable {
    static var typeDisplayRepresentation: TypeDisplayRepresentation {
        TypeDisplayRepresentation(name: "Event")
    }

    static let defaultQuery = EventEntityQuery()

    var id: UUID
    var name: String

    var displayRepresentation: DisplayRepresentation {
        DisplayRepresentation(title: "\(name)")
    }
}

struct EventEntityQuery: EntityQuery {
    func entities(for identifiers: [UUID]) async throws -> [EventEntity] {
        let events = try fetchAll()
        return events.filter { identifiers.contains($0.id) }.map(EventEntity.init(from:))
    }

    func suggestedEntities() async throws -> [EventEntity] {
        try fetchAll().map(EventEntity.init(from:))
    }

    func defaultResult() async -> EventEntity? {
        try? fetchAll().first.map(EventEntity.init(from:))
    }

    private func fetchAll() throws -> [TrackedEvent] {
        let container = try SharedModelContainer.create(cloudKit: false)
        let context = ModelContext(container)
        let descriptor = FetchDescriptor<TrackedEvent>(sortBy: [SortDescriptor(\.sortOrder)])
        return try context.fetch(descriptor)
    }
}

extension EventEntityQuery: EntityStringQuery {
    func entities(matching string: String) async throws -> [EventEntity] {
        let lower = string.lowercased()
        return try fetchAll()
            .filter { $0.name.lowercased().contains(lower) }
            .map(EventEntity.init(from:))
    }
}

extension EventEntity {
    init(from event: TrackedEvent) {
        self.id = event.id
        self.name = event.name
    }
}
