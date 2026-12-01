import Testing
import Foundation
import SwiftUI
@testable import Kount

@Suite("Widget timeline snapshot")
struct WidgetEventTests {
    private let now = Fixed.date(2026, 3, 10, hour: 15)

    private func snapshot(_ timestamps: [Date], colorHex: String = "#FF9500") -> WidgetEvent {
        let event = TrackedEvent(name: "Coffee", iconName: "cup.and.saucer.fill", colorHex: colorHex)
        for timestamp in timestamps {
            event.appendOccurrence(Occurrence(timestamp: timestamp, event: event))
        }
        return WidgetEvent(event: event, now: now, calendar: Fixed.calendar)
    }

    @Test("Copies the event's identity and appearance")
    func identity() {
        let event = TrackedEvent(name: "Coffee", iconName: "cup.and.saucer.fill", colorHex: "#FF9500")
        let widgetEvent = WidgetEvent(event: event, now: now, calendar: Fixed.calendar)
        #expect(widgetEvent.id == event.id)
        #expect(widgetEvent.name == "Coffee")
        #expect(widgetEvent.iconName == "cup.and.saucer.fill")
        #expect(widgetEvent.colorHex == "#FF9500")
    }

    @Test("An event with no occurrences shows zeros")
    func empty() {
        let widgetEvent = snapshot([])
        #expect(widgetEvent.count == 0)
        #expect(widgetEvent.todayCount == 0)
        #expect(widgetEvent.last7Days == [0, 0, 0, 0, 0, 0, 0])
    }

    @Test("Buckets the last 7 days oldest first, with today last")
    func sevenDayBuckets() {
        let widgetEvent = snapshot([
            Fixed.date(2026, 3, 10, hour: 1),
            Fixed.date(2026, 3, 10, hour: 14),
            Fixed.date(2026, 3, 9),
            Fixed.date(2026, 3, 4),
        ])
        #expect(widgetEvent.last7Days == [1, 0, 0, 0, 0, 1, 2])
        #expect(widgetEvent.todayCount == 2)
        #expect(widgetEvent.count == 4)
    }

    @Test("Occurrences older than 7 days count toward the total only")
    func olderThanWindow() {
        let widgetEvent = snapshot([Fixed.date(2026, 3, 3), Fixed.date(2026, 1, 1)])
        #expect(widgetEvent.last7Days == [0, 0, 0, 0, 0, 0, 0])
        #expect(widgetEvent.todayCount == 0)
        #expect(widgetEvent.count == 2)
    }

    @Test("Day boundaries follow the calendar, not a rolling 24 hours")
    func dayBoundary() {
        let widgetEvent = snapshot([Fixed.date(2026, 3, 9, hour: 23), Fixed.date(2026, 3, 10, hour: 0)])
        #expect(widgetEvent.last7Days.suffix(2) == [1, 1])
        #expect(widgetEvent.todayCount == 1)
    }

    @Test("An invalid colour falls back to green")
    func colorFallback() {
        #expect(snapshot([], colorHex: "nope").color == .green)
    }
}
