import Foundation
import SwiftData

@Model
final class Occurrence {
    var timestamp: Date = Date()
    var event: TrackedEvent?

    var id: UUID = UUID()

    init(id: UUID = UUID(), timestamp: Date = Date(), event: TrackedEvent? = nil) {
        self.id = id
        self.timestamp = timestamp
        self.event = event
    }
}
