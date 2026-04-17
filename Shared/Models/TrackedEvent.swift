import Foundation
import SwiftData
import SwiftUI

@Model
final class TrackedEvent {
    var name: String
    var subtitle: String?
    var iconName: String
    var colorHex: String
    var createdAt: Date
    var sortOrder: Int

    @Relationship(deleteRule: .cascade, inverse: \Occurrence.event)
    var occurrences: [Occurrence]

    var id: UUID

    init(
        id: UUID = UUID(),
        name: String,
        subtitle: String? = nil,
        iconName: String = "circle.fill",
        colorHex: String = "#34C759",
        createdAt: Date = Date(),
        sortOrder: Int = 0
    ) {
        self.id = id
        self.name = name
        self.subtitle = subtitle
        self.iconName = iconName
        self.colorHex = colorHex
        self.createdAt = createdAt
        self.sortOrder = sortOrder
        self.occurrences = []
    }

    var totalCount: Int { occurrences.count }

    var lastOccurrence: Date? {
        occurrences.map(\.timestamp).max()
    }

    var color: Color {
        Color(hex: colorHex) ?? .green
    }
}
