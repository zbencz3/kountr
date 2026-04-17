import ActivityKit
import Foundation

struct KountrActivityAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        var count: Int
        var lastIncrementedAt: Date
    }

    var eventID: UUID
    var eventName: String
    var iconName: String
    var colorHex: String
}
