import Foundation
import LocalAuthentication

@MainActor
@Observable
final class BiometricsManager {
    static let shared = BiometricsManager()

    private let enabledKey = "biometrics_enabled"

    private(set) var isLocked: Bool
    var isEnabled: Bool {
        didSet {
            UserDefaults.standard.set(isEnabled, forKey: enabledKey)
            if !isEnabled { isLocked = false }
        }
    }

    init() {
        let enabled = UserDefaults.standard.bool(forKey: "biometrics_enabled")
        self.isEnabled = enabled
        self.isLocked = enabled
    }

    var isBiometricsAvailable: Bool {
        let context = LAContext()
        var error: NSError?
        return context.canEvaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, error: &error)
    }

    var biometricType: String {
        let context = LAContext()
        _ = context.canEvaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, error: nil)
        switch context.biometryType {
        case .faceID: return "Face ID"
        case .touchID: return "Touch ID"
        case .opticID: return "Optic ID"
        default: return "Biometrics"
        }
    }

    var shouldShowLockScreen: Bool { isEnabled && isLocked }

    func lock() {
        if isEnabled { isLocked = true }
    }

    @discardableResult
    func authenticate(reason: String = "Unlock Kountr") async -> Bool {
        let context = LAContext()
        context.localizedCancelTitle = "Cancel"
        var error: NSError?
        guard context.canEvaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, error: &error) else {
            return false
        }
        do {
            let ok = try await context.evaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, localizedReason: reason)
            if ok { isLocked = false }
            return ok
        } catch {
            return false
        }
    }
}
