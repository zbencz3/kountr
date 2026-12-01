import Foundation
import SwiftData
@testable import Kount

/// An in-memory SwiftData stack. Holds the container so it outlives the context.
struct TestStack {
    let container: ModelContainer
    let context: ModelContext

    init() throws {
        let config = ModelConfiguration(isStoredInMemoryOnly: true, cloudKitDatabase: .none)
        container = try ModelContainer(for: TrackedEvent.self, Occurrence.self, configurations: config)
        context = ModelContext(container)
    }

    @discardableResult
    func makeEvent(name: String = "Test", timestamps: [Date] = []) -> TrackedEvent {
        let event = EventStore(modelContext: context).createEvent(
            name: name, subtitle: nil, iconName: "star.fill", colorHex: "#FFCC00"
        )
        for timestamp in timestamps {
            event.appendOccurrence(Occurrence(timestamp: timestamp, event: event))
        }
        try? context.save()
        return event
    }
}

enum Fixed {
    /// Gregorian, UTC, weeks start on Monday: independent of the machine's settings.
    static let calendar: Calendar = {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "UTC")!
        calendar.firstWeekday = 2
        return calendar
    }()

    /// The fixed "now" for tests: Tuesday 10 March 2026, noon UTC.
    static let now = date(2026, 3, 10)

    static func date(_ year: Int, _ month: Int, _ day: Int, hour: Int = 12) -> Date {
        calendar.date(from: DateComponents(year: year, month: month, day: day, hour: hour))!
    }
}

/// Noon UTC on the day `offset` days from `Fixed.now`. Never reads the real clock,
/// so a test cannot change its answer by running across midnight.
func day(_ offset: Int) -> Date {
    Fixed.calendar.date(byAdding: .day, value: offset, to: Fixed.now)!
}
