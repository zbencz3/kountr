import Testing
import Foundation
@testable import Kount

@MainActor
@Suite("BiometricsManager")
struct BiometricsManagerTests {
    @Test("Toggling isEnabled persists to UserDefaults")
    func persistEnabled() {
        let m = BiometricsManager()
        m.isEnabled = false
        m.isEnabled = true
        #expect(UserDefaults.standard.bool(forKey: "biometrics_enabled") == true)
        m.isEnabled = false
        #expect(UserDefaults.standard.bool(forKey: "biometrics_enabled") == false)
    }

    @Test("Disabling clears the locked state")
    func disablingUnlocks() {
        let m = BiometricsManager()
        m.isEnabled = true
        m.lock()
        #expect(m.isLocked == true)
        m.isEnabled = false
        #expect(m.isLocked == false)
    }

    @Test("lock() only locks when isEnabled")
    func lockOnlyWhenEnabled() {
        let m = BiometricsManager()
        m.isEnabled = false
        m.lock()
        #expect(m.isLocked == false)
        m.isEnabled = true
        m.isEnabled = false
        m.isEnabled = true
        m.lock()
        #expect(m.isLocked == true)
        m.isEnabled = false
    }

    @Test("shouldShowLockScreen requires both enabled and locked")
    func shouldShow() {
        let m = BiometricsManager()
        m.isEnabled = false
        #expect(m.shouldShowLockScreen == false)
        m.isEnabled = true
        m.isEnabled = false
        m.isEnabled = true
        #expect(m.shouldShowLockScreen == false)
        m.lock()
        #expect(m.shouldShowLockScreen == true)
        m.isEnabled = false
    }
}
