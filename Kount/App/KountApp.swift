import SwiftUI
import SwiftData

@main
struct KountApp: App {
    @State private var purchaseManager = PurchaseManager()

    private let sharedModelContainer: ModelContainer = {
        guard let container = try? SharedModelContainer.create() else {
            fatalError("Failed to create ModelContainer")
        }
        return container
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
