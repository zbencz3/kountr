import Foundation

/// What the free tier allows. Pro status itself comes only from
/// StoreKit-verified entitlements in `PurchaseManager`.
enum ProGate {
    static func canCreateEvent(isPro: Bool, eventCount: Int) -> Bool {
        isPro || eventCount < Constants.freeEventLimit
    }
}
