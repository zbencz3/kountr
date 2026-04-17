import Foundation
import SwiftData
import SwiftUI

@Model
final class TrackedEvent {
    var name: String = ""
    var subtitle: String?
    var iconName: String = "circle.fill"
    var colorHex: String = "#34C759"
    var createdAt: Date = Date()
    var sortOrder: Int = 0
    var isPinned: Bool = false

    @Relationship(deleteRule: .cascade, inverse: \Occurrence.event)
    var occurrences: [Occurrence] = []

    var id: UUID = UUID()

    init(
        id: UUID = UUID(),
        name: String,
        subtitle: String? = nil,
        iconName: String = "circle.fill",
        colorHex: String = "#34C759",
        createdAt: Date = Date(),
        sortOrder: Int = 0,
        isPinned: Bool = false
    ) {
        self.id = id
        self.name = name
        self.subtitle = subtitle
        self.iconName = iconName
        self.colorHex = colorHex
        self.createdAt = createdAt
        self.sortOrder = sortOrder
        self.isPinned = isPinned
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
