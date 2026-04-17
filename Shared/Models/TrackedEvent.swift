import Foundation
import SwiftData
import SwiftUI

@Model
final class TrackedEvent {
    var name: String = ""
    var subtitle: String?
    var details: String?
    var iconName: String = "circle.fill"
    var colorHex: String = "#34C759"
    var createdAt: Date = Date()
    var sortOrder: Int = 0
    var isPinned: Bool = false

    @Relationship(deleteRule: .cascade, inverse: \Occurrence.event)
    var occurrences: [Occurrence]? = []

    var id: UUID = UUID()

    init(
        id: UUID = UUID(),
        name: String,
        subtitle: String? = nil,
        details: String? = nil,
        iconName: String = "circle.fill",
        colorHex: String = "#34C759",
        createdAt: Date = Date(),
        sortOrder: Int = 0,
        isPinned: Bool = false
    ) {
        self.id = id
        self.name = name
        self.subtitle = subtitle
        self.details = details
        self.iconName = iconName
        self.colorHex = colorHex
        self.createdAt = createdAt
        self.sortOrder = sortOrder
        self.isPinned = isPinned
    }

    var occurrenceList: [Occurrence] { occurrences ?? [] }

    var totalCount: Int { occurrenceList.count }

    var lastOccurrence: Date? {
        occurrenceList.map(\.timestamp).max()
    }

    func appendOccurrence(_ occurrence: Occurrence) {
        if occurrences == nil {
            occurrences = [occurrence]
        } else {
            occurrences?.append(occurrence)
        }
    }

    func removeOccurrence(id: UUID) {
        occurrences?.removeAll { $0.id == id }
    }

    var color: Color {
        Color(hex: colorHex) ?? .green
    }
}
