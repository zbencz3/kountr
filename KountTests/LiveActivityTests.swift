import Testing
import Foundation
@testable import Kount

@Suite("PinnedEventStore")
struct PinnedEventStoreTests {
    @Test("Save and load round-trips a UUID")
    func roundTrip() {
        let id = UUID()
        PinnedEventStore.save(id)
        #expect(PinnedEventStore.load() == id)
        PinnedEventStore.save(nil)
    }

    @Test("Save nil clears the stored ID")
    func clear() {
        PinnedEventStore.save(UUID())
        PinnedEventStore.save(nil)
        #expect(PinnedEventStore.load() == nil)
    }

    @Test("Replacing a saved ID returns the newer one")
    func replace() {
        let first = UUID()
        let second = UUID()
        PinnedEventStore.save(first)
        PinnedEventStore.save(second)
        #expect(PinnedEventStore.load() == second)
        PinnedEventStore.save(nil)
    }
}
