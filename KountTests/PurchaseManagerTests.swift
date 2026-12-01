import Testing
import Foundation
import StoreKit
import StoreKitTest
@testable import Kount

/// Runs PurchaseManager against a local StoreKit test session. The product in
/// `KountrTest.storekit` is test data; the real price lives in App Store Connect.
@MainActor
@Suite("PurchaseManager", .serialized)
struct PurchaseManagerTests {
    private static let productID = "com.isylva.kount.pro"

    private func makeSession() throws -> SKTestSession {
        let session = try SKTestSession(configurationFileNamed: "KountrTest")
        session.disableDialogs = true
        session.clearTransactions()
        return session
    }

    /// Re-reads entitlements until `condition` holds, for up to 20 seconds.
    /// StoreKit delivers test transactions asynchronously, and slowly on a cold simulator.
    private func refresh(_ manager: PurchaseManager, until condition: () -> Bool) async {
        for _ in 0..<200 {
            await manager.updatePurchasedProducts()
            if condition() { return }
            try? await Task.sleep(for: .milliseconds(100))
        }
    }

    @Test("Without a purchase the user is not Pro")
    func notProByDefault() async throws {
        _ = try makeSession()
        let manager = PurchaseManager()

        await manager.loadProducts()

        #expect(manager.product?.id == Self.productID)
        #expect(manager.errorMessage == nil)
        #expect(!manager.isPro)
    }

    @Test("A verified purchase unlocks Pro")
    func purchaseUnlocksPro() async throws {
        let session = try makeSession()
        let manager = PurchaseManager()
        await manager.loadProducts()

        try await session.buyProduct(identifier: Self.productID)
        await refresh(manager) { manager.isPro }

        #expect(manager.isPro)
        #expect(manager.purchasedProductIDs == [Self.productID])
    }

    @Test("A refund removes Pro")
    func refundRemovesPro() async throws {
        let session = try makeSession()
        let manager = PurchaseManager()
        let transaction = try await session.buyProduct(identifier: Self.productID)
        await refresh(manager) { manager.isPro }
        try #require(manager.isPro)

        try session.refundTransaction(identifier: UInt(transaction.id))
        await refresh(manager) { !manager.isPro }

        #expect(!manager.isPro)
    }
}
