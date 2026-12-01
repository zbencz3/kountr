import Testing
import Foundation
import SwiftData
import SwiftUI
@testable import Kount

@Suite("TrackedEvent")
struct TrackedEventTests {
    @Test("New event starts with zero occurrences")
    func newEventZeroCount() {
        let event = TrackedEvent(name: "Test")
        #expect(event.totalCount == 0)
        #expect(event.lastOccurrence == nil)
    }

    @Test("Default icon and color are set")
    func defaultValues() {
        let event = TrackedEvent(name: "Test")
        #expect(event.iconName == "circle.fill")
        #expect(event.colorHex == "#34C759")
        #expect(event.sortOrder == 0)
    }
}

@Suite("EventStore")
struct EventStoreTests {
    private func makeStore() throws -> EventStore {
        let config = ModelConfiguration(isStoredInMemoryOnly: true)
        let container = try ModelContainer(
            for: TrackedEvent.self, Occurrence.self,
            configurations: config
        )
        return EventStore(modelContext: ModelContext(container))
    }

    @Test("Create and fetch event")
    func createAndFetch() throws {
        let store = try makeStore()
        store.createEvent(name: "Coffee", subtitle: nil, iconName: "cup.and.saucer.fill", colorHex: "#FF9500")
        let events = store.fetchAllEvents()
        #expect(events.count == 1)
        #expect(events[0].name == "Coffee")
        #expect(events[0].iconName == "cup.and.saucer.fill")
    }

    @Test("Add occurrence increments count")
    func addOccurrence() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Test", subtitle: nil, iconName: "star.fill", colorHex: "#FFCC00")
        store.addOccurrence(to: event)
        store.addOccurrence(to: event)
        #expect(event.totalCount == 2)
        #expect(event.lastOccurrence != nil)
    }

    @Test("Remove last occurrence decrements count")
    func removeLastOccurrence() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Test", subtitle: nil, iconName: "star.fill", colorHex: "#FFCC00")
        store.addOccurrence(to: event)
        store.addOccurrence(to: event)
        store.removeLastOccurrence(from: event)
        #expect(event.totalCount == 1)
    }

    @Test("Delete event removes it from store")
    func deleteEvent() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Delete Me", subtitle: nil, iconName: "trash", colorHex: "#FF3B30")
        store.deleteEvent(event)
        #expect(store.fetchAllEvents().isEmpty)
    }

    @Test("Update event modifies properties")
    func updateEvent() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Old Name", subtitle: nil, iconName: "star.fill", colorHex: "#FF3B30")
        store.updateEvent(event, name: "New Name", subtitle: "New Subtitle", iconName: "heart.fill", colorHex: "#007AFF")
        #expect(event.name == "New Name")
        #expect(event.subtitle == "New Subtitle")
        #expect(event.iconName == "heart.fill")
        #expect(event.colorHex == "#007AFF")
    }

    @Test("Update subtitle from nil to value persists")
    func updateSubtitleNilToValue() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Test", subtitle: nil, iconName: "star.fill", colorHex: "#FFCC00")
        store.updateEvent(event, name: "Test", subtitle: "Hello", iconName: "star.fill", colorHex: "#FFCC00")
        let fetched = store.fetchAllEvents().first
        #expect(fetched?.subtitle == "Hello")
    }

    @Test("Update subtitle from value to different value persists")
    func updateSubtitleValueChange() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Test", subtitle: "Old", iconName: "star.fill", colorHex: "#FFCC00")
        store.updateEvent(event, name: "Test", subtitle: "New", iconName: "star.fill", colorHex: "#FFCC00")
        let fetched = store.fetchAllEvents().first
        #expect(fetched?.subtitle == "New")
    }

    @Test("Update subtitle from value to nil clears it")
    func updateSubtitleValueToNil() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Test", subtitle: "Initial", iconName: "star.fill", colorHex: "#FFCC00")
        store.updateEvent(event, name: "Test", subtitle: nil, iconName: "star.fill", colorHex: "#FFCC00")
        let fetched = store.fetchAllEvents().first
        #expect(fetched?.subtitle == nil)
    }

    @Test("Repeated subtitle edits each persist")
    func repeatedSubtitleEdits() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Test", subtitle: "One", iconName: "star.fill", colorHex: "#FFCC00")
        store.updateEvent(event, name: "Test", subtitle: "Two", iconName: "star.fill", colorHex: "#FFCC00")
        store.updateEvent(event, name: "Test", subtitle: "Three", iconName: "star.fill", colorHex: "#FFCC00")
        store.updateEvent(event, name: "Test", subtitle: "Four", iconName: "star.fill", colorHex: "#FFCC00")
        #expect(event.subtitle == "Four")
        let fetched = store.fetchAllEvents().first
        #expect(fetched?.subtitle == "Four")
    }

    @Test("Updating only subtitle leaves other fields intact")
    func updateOnlySubtitle() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Coffee", subtitle: nil, iconName: "cup.and.saucer.fill", colorHex: "#FF9500")
        store.updateEvent(event, name: "Coffee", subtitle: "morning", iconName: "cup.and.saucer.fill", colorHex: "#FF9500")
        #expect(event.name == "Coffee")
        #expect(event.subtitle == "morning")
        #expect(event.iconName == "cup.and.saucer.fill")
        #expect(event.colorHex == "#FF9500")
    }

    @Test("Create event with details persists")
    func createWithDetails() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Journal", subtitle: nil, details: "Daily entries", iconName: "book.fill", colorHex: "#34C759")
        #expect(event.details == "Daily entries")
        let fetched = store.fetchAllEvents().first
        #expect(fetched?.details == "Daily entries")
    }

    @Test("Update details transitions persist")
    func updateDetailsTransitions() throws {
        let store = try makeStore()
        let event = store.createEvent(name: "Test", subtitle: nil, details: nil, iconName: "star.fill", colorHex: "#FFCC00")
        store.updateEvent(event, name: "Test", subtitle: nil, details: "First note", iconName: "star.fill", colorHex: "#FFCC00")
        #expect(event.details == "First note")
        store.updateEvent(event, name: "Test", subtitle: nil, details: "Revised note", iconName: "star.fill", colorHex: "#FFCC00")
        #expect(event.details == "Revised note")
        store.updateEvent(event, name: "Test", subtitle: nil, details: nil, iconName: "star.fill", colorHex: "#FFCC00")
        #expect(event.details == nil)
    }

    @Test("Reorder events updates sortOrder")
    func reorderEvents() throws {
        let store = try makeStore()
        let a = store.createEvent(name: "A", subtitle: nil, iconName: "a.circle", colorHex: "#007AFF")
        let b = store.createEvent(name: "B", subtitle: nil, iconName: "b.circle", colorHex: "#FF9500")
        store.reorderEvents([b, a])
        #expect(b.sortOrder == 0)
        #expect(a.sortOrder == 1)
    }

    @Test("Events are sorted by sortOrder")
    func fetchOrder() throws {
        let store = try makeStore()
        let a = store.createEvent(name: "A", subtitle: nil, iconName: "a.circle", colorHex: "#007AFF")
        let b = store.createEvent(name: "B", subtitle: nil, iconName: "b.circle", colorHex: "#FF9500")
        store.reorderEvents([b, a])
        let fetched = store.fetchAllEvents()
        #expect(fetched[0].name == "B")
        #expect(fetched[1].name == "A")
    }
}

@MainActor
@Suite("Daily Occurrence Counts")
struct DailyOccurrenceCountsTests {
    private func makeContext() throws -> ModelContext {
        let config = ModelConfiguration(isStoredInMemoryOnly: true)
        let container = try ModelContainer(for: TrackedEvent.self, Occurrence.self, configurations: config)
        return ModelContext(container)
    }

    @Test("Groups occurrences by startOfDay regardless of time")
    func groupingByDay() throws {
        let context = try makeContext()
        let event = TrackedEvent(name: "Test")
        context.insert(event)
        let calendar = Calendar.current
        let today = calendar.startOfDay(for: Date())
        let laterToday = calendar.date(byAdding: .hour, value: 6, to: today) ?? today
        let yesterday = calendar.date(byAdding: .day, value: -1, to: today) ?? today

        event.appendOccurrence(Occurrence(timestamp: today, event: event))
        event.appendOccurrence(Occurrence(timestamp: laterToday, event: event))
        event.appendOccurrence(Occurrence(timestamp: yesterday, event: event))

        let vm = EventDetailViewModel(event: event, modelContext: context, now: { Date() }, calendar: .current)
        let counts = vm.dailyOccurrenceCounts()
        #expect(counts[today] == 2)
        #expect(counts[calendar.startOfDay(for: yesterday)] == 1)
    }

    @Test("No occurrences returns empty map")
    func empty() throws {
        let context = try makeContext()
        let event = TrackedEvent(name: "Empty")
        context.insert(event)
        let vm = EventDetailViewModel(event: event, modelContext: context, now: { Date() }, calendar: .current)
        #expect(vm.dailyOccurrenceCounts().isEmpty)
    }
}

@Suite("Color+Hex")
struct ColorHexTests {
    @Test("Valid hex with hash parses")
    func validHexWithHash() {
        #expect(Color(hex: "#FF3B30") != nil)
    }

    @Test("Valid hex without hash parses")
    func validHexWithoutHash() {
        #expect(Color(hex: "FF3B30") != nil)
    }

    @Test("Invalid hex returns nil")
    func invalidHex() {
        #expect(Color(hex: "not a color") == nil)
        #expect(Color(hex: "#GGG") == nil)
        #expect(Color(hex: "") == nil)
    }
}
