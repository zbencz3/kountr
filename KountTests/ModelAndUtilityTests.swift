import Testing
import Foundation
import SwiftData
import SwiftUI
@testable import Kount

@Suite("Free tier gate")
struct ProGateTests {
    @Test("Free users can create events up to the limit")
    func freeBelowLimit() {
        for count in 0..<Constants.freeEventLimit {
            #expect(ProGate.canCreateEvent(isPro: false, eventCount: count))
        }
    }

    @Test("Free users are stopped at the limit")
    func freeAtLimit() {
        #expect(!ProGate.canCreateEvent(isPro: false, eventCount: Constants.freeEventLimit))
        #expect(!ProGate.canCreateEvent(isPro: false, eventCount: Constants.freeEventLimit + 5))
    }

    @Test("Pro users have no limit")
    func proUnlimited() {
        #expect(ProGate.canCreateEvent(isPro: true, eventCount: Constants.freeEventLimit))
        #expect(ProGate.canCreateEvent(isPro: true, eventCount: 10_000))
    }

    @Test("The free palette and icons are subsets of the Pro ones")
    func freeSetsAreSubsets() {
        #expect(Set(Constants.freeEventIcons).isSubset(of: Constants.eventIcons))
        #expect(Set(Constants.freeEventColors).isSubset(of: Constants.eventColors))
        #expect(Constants.eventColors.allSatisfy { Color(hex: $0) != nil })
    }
}

@Suite("Model relationships")
struct ModelRelationshipTests {
    @Test("Deleting an event cascades to its occurrences")
    func cascadeDelete() throws {
        let stack = try TestStack()
        let event = stack.makeEvent(timestamps: [day(-1), day(0)])

        EventStore(modelContext: stack.context).deleteEvent(event)

        #expect(try stack.context.fetch(FetchDescriptor<Occurrence>()).isEmpty)
    }

    @Test("Deleting one occurrence leaves the others")
    func deleteOccurrence() throws {
        let stack = try TestStack()
        let event = stack.makeEvent(timestamps: [day(-2), day(-1), day(0)])
        let middle = try #require(event.occurrenceList.first { $0.timestamp == day(-1) })

        EventStore(modelContext: stack.context).deleteOccurrence(middle)

        #expect(event.occurrenceList.map(\.timestamp).sorted() == [day(-2), day(0)])
        #expect(try stack.context.fetch(FetchDescriptor<Occurrence>()).count == 2)
    }

    @Test("New events are appended after the highest sort order")
    func sortOrderAppends() throws {
        let stack = try TestStack()
        let store = EventStore(modelContext: stack.context)
        let first = stack.makeEvent(name: "A")
        let second = stack.makeEvent(name: "B")
        store.deleteEvent(first)

        let third = stack.makeEvent(name: "C")

        #expect(third.sortOrder == second.sortOrder + 1)
    }

    @Test("Last occurrence is the newest timestamp, whatever the insert order")
    func lastOccurrence() {
        let event = TrackedEvent(name: "Test")
        for timestamp in [day(-1), day(0), day(-5)] {
            event.appendOccurrence(Occurrence(timestamp: timestamp, event: event))
        }
        #expect(event.lastOccurrence == day(0))
        #expect(event.totalCount == 3)
    }

    @Test("An unparseable colour falls back to green")
    func colorFallback() {
        #expect(TrackedEvent(name: "Test", colorHex: "zzz").color == .green)
    }
}

@Suite("Date helpers")
struct DateHelperTests {
    @Test("Start of week is the calendar's first weekday at midnight")
    func startOfWeek() {
        let thursday = Fixed.date(2026, 3, 5, hour: 17)
        #expect(thursday.startOfWeek(using: Fixed.calendar) == Fixed.date(2026, 3, 2, hour: 0))
    }

    @Test("Start of week crosses a year boundary correctly")
    func startOfWeekAcrossYears() {
        let newYearsDay = Fixed.date(2026, 1, 1)
        #expect(newYearsDay.startOfWeek(using: Fixed.calendar) == Fixed.date(2025, 12, 29, hour: 0))
    }

    @Test("Start of month is the first day at midnight")
    func startOfMonth() {
        #expect(Fixed.date(2026, 3, 31, hour: 23).startOfMonth(using: Fixed.calendar) == Fixed.date(2026, 3, 1, hour: 0))
    }

    @Test("Labels are not empty")
    func labels() {
        let date = Fixed.date(2026, 3, 5)
        #expect(!date.weekLabel.isEmpty)
        #expect(date.monthLabel.contains("2026"))
        #expect(!date.shortDateString.isEmpty)
        #expect(!date.relativeString.isEmpty)
    }
}

@Suite("Color hex round trip")
struct ColorHexRoundTripTests {
    @Test("A colour converts back to the hex it was made from", arguments: ["#FF3B30", "#34C759", "#007AFF", "#000000", "#FFFFFF"])
    func roundTrip(hex: String) throws {
        let color = try #require(Color(hex: hex))
        #expect(color.hexString == hex)
    }

    @Test("Surrounding whitespace is ignored; wrong lengths are rejected")
    func parsing() {
        #expect(Color(hex: "  #FF3B30\n") != nil)
        #expect(Color(hex: "#FFF") == nil)
        #expect(Color(hex: "#FF3B30FF") == nil)
    }
}
