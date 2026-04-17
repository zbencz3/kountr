import SwiftUI
import SwiftData

@main
struct KountApp: App {
    @State private var purchaseManager = PurchaseManager()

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
            EventListView()
                .environment(purchaseManager)
                .preferredColorScheme(.dark)
        }
        .modelContainer(sharedModelContainer)
    }
}
