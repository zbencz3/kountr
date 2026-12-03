import Foundation
import UIKit

/// Plays the tap haptics, unless the user has turned them off in Settings.
@MainActor
struct Haptics {
    nonisolated static let enabledKey = "haptics_enabled"

    private let defaults: UserDefaults
    private let play: (UIImpactFeedbackGenerator.FeedbackStyle) -> Void

    init(
        defaults: UserDefaults = .standard,
        play: @escaping (UIImpactFeedbackGenerator.FeedbackStyle) -> Void = { style in
            UIImpactFeedbackGenerator(style: style).impactOccurred()
        }
    ) {
        self.defaults = defaults
        self.play = play
    }

    /// On unless the user switched it off.
    var isEnabled: Bool {
        defaults.object(forKey: Self.enabledKey) as? Bool ?? true
    }

    func impact(_ style: UIImpactFeedbackGenerator.FeedbackStyle) {
        guard isEnabled else { return }
        play(style)
    }
}
