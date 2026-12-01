import Testing
import Foundation
import SwiftData
@testable import Kount

@MainActor
@Suite("EventListViewModel")
struct EventListViewModelTests {
    @Test("Loads events in sort order with counts and last occurrence")
    func loadsEventsWithCounts() throws {
        let stack = try TestStack()
        stack.makeEvent(name: "A", timestamps: [day(-2), day(-1)])
        stack.makeEvent(name: "B")

        let vm = EventListViewModel(modelContext: stack.context)

        #expect(vm.events.map(\.name) == ["A", "B"])
        #expect(vm.totalCount(for: vm.events[0]) == 2)
        #expect(vm.lastOccurrence(for: vm.events[0]) == day(-1))
        #expect(vm.totalCount(for: vm.events[1]) == 0)
        #expect(vm.lastOccurrence(for: vm.events[1]) == nil)
    }

    @Test("Increment adds one occurrence and refreshes the count")
    func increment() throws {
        let stack = try TestStack()
        let event = stack.makeEvent()
        let vm = EventListViewModel(modelContext: stack.context)

        vm.increment(event)
        vm.increment(event)

        #expect(vm.totalCount(for: event) == 2)
        #expect(vm.lastOccurrence(for: event) != nil)
        #expect(try stack.context.fetch(FetchDescriptor<Occurrence>()).count == 2)
    }

    @Test("Remove last occurrence deletes the newest one only")
    func removeLast() throws {
        let stack = try TestStack()
        let event = stack.makeEvent(timestamps: [day(-3), day(-1), day(-2)])
        let vm = EventListViewModel(modelContext: stack.context)

        vm.removeLastOccurrence(from: event)

        #expect(vm.totalCount(for: event) == 2)
        #expect(vm.lastOccurrence(for: event) == day(-2))
    }

    @Test("Remove last occurrence on an empty event does nothing")
    func removeLastWhenEmpty() throws {
        let stack = try TestStack()
        let event = stack.makeEvent()
        let vm = EventListViewModel(modelContext: stack.context)

        vm.removeLastOccurrence(from: event)

        #expect(vm.totalCount(for: event) == 0)
    }

    @Test("Deleting an event removes it and its occurrences")
    func deleteEvent() throws {
        let stack = try TestStack()
        let doomed = stack.makeEvent(name: "Doomed", timestamps: [day(-1), day(0)])
        stack.makeEvent(name: "Kept", timestamps: [day(0)])
        let vm = EventListViewModel(modelContext: stack.context)

        vm.deleteEvent(doomed)

        #expect(vm.events.map(\.name) == ["Kept"])
        #expect(try stack.context.fetch(FetchDescriptor<Occurrence>()).count == 1)
    }

    @Test("Moving events persists the new order")
    func moveEvents() throws {
        let stack = try TestStack()
        for name in ["A", "B", "C"] { stack.makeEvent(name: name) }
        let vm = EventListViewModel(modelContext: stack.context)

        vm.moveEvents(from: IndexSet(integer: 2), to: 0)

        #expect(vm.events.map(\.name) == ["C", "A", "B"])
        let reloaded = EventListViewModel(modelContext: stack.context)
        #expect(reloaded.events.map(\.name) == ["C", "A", "B"])
    }

    @Test("Pinned event ID reflects the pinned event")
    func pinnedEventID() throws {
        let stack = try TestStack()
        stack.makeEvent(name: "A")
        let pinned = stack.makeEvent(name: "B")
        let vm = EventListViewModel(modelContext: stack.context)
        #expect(vm.pinnedEventID == nil)

        pinned.isPinned = true
        vm.loadEvents()

        #expect(vm.pinnedEventID == pinned.id)
    }

    // MARK: - CSV import

    private let twoEventCSV = """
    event_name,event_subtitle,event_icon,event_color,occurrence_timestamp
    Coffee,morning,cup.and.saucer.fill,#FF9500,2026-01-01T10:00:00Z
    Coffee,morning,cup.and.saucer.fill,#FF9500,2026-01-02T10:00:00Z
    Run,,figure.run,#34C759,2026-01-01T08:00:00Z
    """

    @Test("Import creates events with their occurrences and reports how many were created")
    func importCreatesEvents() throws {
        let stack = try TestStack()
        let vm = EventListViewModel(modelContext: stack.context)

        let created = try vm.importCSV(data: Data(twoEventCSV.utf8))

        #expect(created == 2)
        let coffee = try #require(vm.events.first { $0.name == "Coffee" })
        #expect(vm.totalCount(for: coffee) == 2)
        #expect(coffee.subtitle == "morning")
        #expect(coffee.iconName == "cup.and.saucer.fill")
        #expect(coffee.colorHex == "#FF9500")
    }

    @Test("Importing the same file twice adds nothing")
    func importIsIdempotent() throws {
        let stack = try TestStack()
        let vm = EventListViewModel(modelContext: stack.context)
        try vm.importCSV(data: Data(twoEventCSV.utf8))

        let created = try vm.importCSV(data: Data(twoEventCSV.utf8))

        #expect(created == 0)
        #expect(vm.events.count == 2)
        #expect(try stack.context.fetch(FetchDescriptor<Occurrence>()).count == 3)
    }

    @Test("Import merges into an existing event with the same name")
    func importMergesByName() throws {
        let stack = try TestStack()
        let existing = stack.makeEvent(name: "Coffee", timestamps: [Fixed.date(2025, 12, 31)])
        existing.subtitle = "kept"
        let vm = EventListViewModel(modelContext: stack.context)

        let created = try vm.importCSV(data: Data(twoEventCSV.utf8))

        #expect(created == 1)
        #expect(vm.totalCount(for: existing) == 3)
        #expect(existing.subtitle == "kept")
        #expect(existing.iconName == "cup.and.saucer.fill")
    }

    @Test("Import of a malformed file throws and changes nothing")
    func importMalformedThrows() throws {
        let stack = try TestStack()
        let vm = EventListViewModel(modelContext: stack.context)

        #expect(throws: CSVService.ImportError.self) {
            try vm.importCSV(data: Data("timestamp\n2026-01-01T10:00:00Z\n".utf8))
        }
        #expect(vm.events.isEmpty)
    }

    @Test("Export then import on the same data does not duplicate occurrences")
    func exportImportRoundTripOnLiveData() throws {
        let stack = try TestStack()
        let event = stack.makeEvent(name: "Coffee")
        let vm = EventListViewModel(modelContext: stack.context)
        vm.increment(event)
        vm.increment(event)

        try vm.importCSV(data: vm.exportCSV())

        // Known bug: re-importing an export duplicates occurrences. Remove `withKnownIssue` when fixed.
        withKnownIssue("Re-importing an export duplicates occurrences") {
            #expect(vm.totalCount(for: event) == 2)
        }
    }

    // MARK: - JSON export

    @Test("JSON export lists every event with sorted occurrences")
    func exportJSON() throws {
        let stack = try TestStack()
        stack.makeEvent(name: "Coffee", timestamps: [Fixed.date(2026, 1, 2), Fixed.date(2026, 1, 1)])
        let vm = EventListViewModel(modelContext: stack.context)

        let data = try #require(vm.exportJSON())

        struct Exported: Decodable {
            let name: String
            let occurrences: [Date]
        }
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        let decoded = try decoder.decode([Exported].self, from: data)
        #expect(decoded.count == 1)
        #expect(decoded[0].name == "Coffee")
        #expect(decoded[0].occurrences == [Fixed.date(2026, 1, 1), Fixed.date(2026, 1, 2)])
    }
}
