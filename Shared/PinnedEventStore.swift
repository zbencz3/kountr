import Foundation

enum PinnedEventStore {
    private static let key = "pinned_event_id"

    static var defaults: UserDefaults? {
        UserDefaults(suiteName: "group.com.isylva.kount")
    }

    static func load() -> UUID? {
        guard let raw = defaults?.string(forKey: key) else { return nil }
        return UUID(uuidString: raw)
    }

    static func save(_ id: UUID?) {
        if let id {
            defaults?.set(id.uuidString, forKey: key)
        } else {
            defaults?.removeObject(forKey: key)
        }
    }
}
