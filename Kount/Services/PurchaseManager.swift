import Foundation
import StoreKit
import SwiftUI

@MainActor
@Observable
final class PurchaseManager {
    private static let productID = "com.isylva.kount.pro"
    private static let appGroupID = "group.com.isylva.kount"
    private static let proKey = "is_pro_unlocked"

    private(set) var product: Product?
    private(set) var purchasedProductIDs: Set<String> = []
    private(set) var isLoading = false
    private(set) var errorMessage: String?

    nonisolated(unsafe) private var transactionListener: Task<Void, Never>?

    var isPro: Bool { !purchasedProductIDs.isEmpty }

    init() {
        transactionListener = listenForTransactions()
        Task {
            await loadProducts()
            await updatePurchasedProducts()
        }
    }

    deinit {
        transactionListener?.cancel()
    }

    func loadProducts() async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }
        do {
            let products = try await Product.products(for: [Self.productID])
            product = products.first
            if product == nil {
                errorMessage = "Product \(Self.productID) not found in App Store Connect."
            }
        } catch {
            errorMessage = "Failed to load product: \(error.localizedDescription)"
        }
    }

    func purchase() async {
        guard let product else {
            errorMessage = "No product loaded. Tap Reload."
            return
        }
        isLoading = true
        errorMessage = nil

        do {
            let result = try await product.purchase()
            switch result {
            case .success(let verification):
                let transaction = try checkVerified(verification)
                await transaction.finish()
                await updatePurchasedProducts()
            case .userCancelled:
                break
            case .pending:
                errorMessage = "Purchase is pending approval."
            @unknown default:
                break
            }
        } catch {
            errorMessage = "Purchase failed: \(error.localizedDescription)"
        }

        isLoading = false
    }

    func restore() async {
        isLoading = true
        errorMessage = nil
        do {
            try await AppStore.sync()
            await updatePurchasedProducts()
            if !isPro {
                errorMessage = "No purchase found"
            }
        } catch {
            errorMessage = "Restore failed"
        }
        isLoading = false
    }

    /// Re-reads the StoreKit-verified entitlements. Internal so tests can await it.
    func updatePurchasedProducts() async {
        var purchased: Set<String> = []
        for await result in Transaction.currentEntitlements {
            if let transaction = try? checkVerified(result) {
                purchased.insert(transaction.productID)
            }
        }
        purchasedProductIDs = purchased
        syncToAppGroup()
    }

    private func checkVerified<T>(_ result: VerificationResult<T>) throws -> T {
        switch result {
        case .verified(let safe):
            return safe
        case .unverified:
            throw StoreError.failedVerification
        }
    }

    private func listenForTransactions() -> Task<Void, Never> {
        Task.detached { [weak self] in
            for await result in Transaction.updates {
                if let transaction = try? result.payloadValue {
                    await transaction.finish()
                    await self?.updatePurchasedProducts()
                }
            }
        }
    }

    private func syncToAppGroup() {
        guard let defaults = UserDefaults(suiteName: Self.appGroupID) else { return }
        defaults.set(isPro, forKey: Self.proKey)
    }

    static func isProFromAppGroup() -> Bool {
        UserDefaults(suiteName: appGroupID)?.bool(forKey: proKey) ?? false
    }

    enum StoreError: Error {
        case failedVerification
    }
}
