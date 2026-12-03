import Testing
import Foundation
import SwiftData
import UIKit
@testable import Kount

@MainActor
@Suite("Haptics")
struct HapticsTests {
    private func makeDefaults() -> UserDefaults {
        let name = "HapticsTests-\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: name)!
        defaults.removePersistentDomain(forName: name)
        return defaults
    }

    private final class Recorder {
        var styles: [UIImpactFeedbackGenerator.FeedbackStyle] = []
    }

    @Test("On by default")
    func onByDefault() {
        #expect(Haptics(defaults: makeDefaults()).isEnabled)
    }

    @Test("Setting survives a new instance on the same defaults")
    func persists() {
        let defaults = makeDefaults()
        defaults.set(false, forKey: Haptics.enabledKey)
        #expect(!Haptics(defaults: defaults).isEnabled)
    }

    @Test("Increment and remove play haptics when on")
    func playsWhenOn() throws {
        let recorder = Recorder()
        let stack = try TestStack()
        let event = stack.makeEvent(timestamps: [Date(timeIntervalSince1970: 1_000)])
        let haptics = Haptics(defaults: makeDefaults()) { recorder.styles.append($0) }
        let vm = EventListViewModel(modelContext: stack.context, haptics: haptics)

        vm.increment(event)
        vm.removeLastOccurrence(from: event)

        #expect(recorder.styles == [.medium, .light])
    }

    @Test("Increment and remove stay silent when off")
    func silentWhenOff() throws {
        let recorder = Recorder()
        let defaults = makeDefaults()
        defaults.set(false, forKey: Haptics.enabledKey)
        let stack = try TestStack()
        let event = stack.makeEvent(timestamps: [Date(timeIntervalSince1970: 1_000)])
        let haptics = Haptics(defaults: defaults) { recorder.styles.append($0) }
        let vm = EventListViewModel(modelContext: stack.context, haptics: haptics)

        vm.increment(event)
        vm.removeLastOccurrence(from: event)

        #expect(recorder.styles.isEmpty)
        #expect(vm.totalCount(for: event) == 1)
    }
}
