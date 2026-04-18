import SwiftUI
import SwiftData

@main
struct KountApp: App {
    @State private var purchaseManager = PurchaseManager()
    @State private var biometrics = BiometricsManager.shared
    @Environment(\.scenePhase) private var scenePhase
    @AppStorage("has_seen_onboarding") private var hasSeenOnboarding = false

    private let sharedModelContainer: ModelContainer = {
        if let container = try? SharedModelContainer.create(cloudKit: true) {
            return container
        }
        if let container = try? SharedModelContainer.create(cloudKit: false) {
            return container
        }
        fatalError("Failed to create ModelContainer")
    }()

    var body: some Scene {
        WindowGroup {
            ZStack {
                EventListView()
                    .environment(purchaseManager)
                    .environment(biometrics)
                    .preferredColorScheme(.dark)

                if biometrics.shouldShowLockScreen {
                    LockScreenView()
                        .environment(biometrics)
                        .transition(.opacity)
                } else if !hasSeenOnboarding {
                    OnboardingView {
                        withAnimation { hasSeenOnboarding = true }
                    }
                    .transition(.opacity)
                }
            }
            .onChange(of: scenePhase) { _, new in
                switch new {
                case .background, .inactive:
                    biometrics.lock()
                case .active:
                    if biometrics.shouldShowLockScreen {
                        Task { await biometrics.authenticate() }
                    }
                @unknown default: break
                }
            }
        }
        .modelContainer(sharedModelContainer)
    }
}
