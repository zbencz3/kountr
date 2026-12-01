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

    static func date(_ year: Int, _ month: Int, _ day: Int, hour: Int = 12, calendar: Calendar = Fixed.calendar) -> Date {
        calendar.date(from: DateComponents(year: year, month: month, day: day, hour: hour))!
    }
}

/// Noon on the day `offset` days from today, in the current calendar.
func day(_ offset: Int) -> Date {
    let calendar = Calendar.current
    let noon = calendar.date(bySettingHour: 12, minute: 0, second: 0, of: Date())!
    return calendar.date(byAdding: .day, value: offset, to: noon)!
}
