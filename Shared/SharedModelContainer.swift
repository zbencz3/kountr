import Foundation
import SwiftData

enum SharedModelContainer {
    static func create(cloudKit: Bool = true) throws -> ModelContainer {
        let schema = Schema([TrackedEvent.self, Occurrence.self])
        let config = ModelConfiguration(
            "Kount",
            schema: schema,
            groupContainer: .identifier("group.com.isylva.kount"),
            cloudKitDatabase: cloudKit ? .automatic : .none
        )
        return try ModelContainer(for: schema, configurations: [config])
    }
}
