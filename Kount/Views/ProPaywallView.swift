import SwiftUI
import StoreKit

struct ProPaywallView: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(PurchaseManager.self) private var purchaseManager

    var body: some View {
        NavigationStack {
            ZStack {
                KountColors.background.ignoresSafeArea()

                ScrollView {
                    VStack(spacing: 24) {
                        headerSection
                        featuresSection
                        purchaseSection
                    }
                    .padding(16)
                    .padding(.top, 8)
                }
            }
            .navigationTitle("Kountr Pro")
            .navigationBarTitleDisplayMode(.inline)
            .toolbarColorScheme(.dark, for: .navigationBar)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Close") { dismiss() }
                        .foregroundStyle(KountColors.textSecondary)
                }
            }
        }
    }

    // MARK: - Header

    private var headerSection: some View {
        VStack(spacing: 12) {
            Image(systemName: "star.circle.fill")
                .font(.system(size: 56))
                .foregroundStyle(KountColors.accentYellow)

            Text("Unlock Everything")
                .font(KountFonts.titleLarge)
                .foregroundStyle(KountColors.textPrimary)

            Text("One-time purchase. No subscriptions.")
                .font(KountFonts.caption)
                .foregroundStyle(KountColors.textSecondary)
        }
        .padding(.top, 8)
    }

    // MARK: - Features

    private var featuresSection: some View {
        VStack(spacing: 0) {
            featureRow(icon: "infinity", title: "Unlimited Events", subtitle: "Free tier limited to 3")
            Divider().background(KountColors.cardBorder)
            featureRow(icon: "chart.bar.fill", title: "Charts & Statistics", subtitle: "Activity graphs, streaks, averages")
            Divider().background(KountColors.cardBorder)
            featureRow(icon: "square.grid.2x2.fill", title: "All Icons & Colors", subtitle: "Full library of 48 icons and 16 colors")
            Divider().background(KountColors.cardBorder)
            featureRow(icon: "square.and.arrow.up", title: "Data Export", subtitle: "Export your data as JSON")
            Divider().background(KountColors.cardBorder)
            featureRow(icon: "icloud.fill", title: "iCloud Sync", subtitle: "Data persists across devices")
            Divider().background(KountColors.cardBorder)
            featureRow(icon: "rectangle.on.rectangle.fill", title: "Advanced Widget", subtitle: "Multi-event widget with quick +1")
        }
        .padding(16)
        .background(KountColors.cardBackground)
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(
            RoundedRectangle(cornerRadius: 12)
                .stroke(KountColors.cardBorder, lineWidth: 0.5)
        )
    }

    private func featureRow(icon: String, title: String, subtitle: String) -> some View {
        HStack(spacing: 12) {
            Image(systemName: icon)
                .font(.system(size: 16))
                .foregroundStyle(KountColors.accentGreen)
                .frame(width: 28)

            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                    .font(KountFonts.cardTitle)
                    .foregroundStyle(KountColors.textPrimary)
                Text(subtitle)
                    .font(KountFonts.caption)
                    .foregroundStyle(KountColors.textSecondary)
            }

            Spacer()

            Image(systemName: "checkmark")
                .font(.system(size: 12, weight: .bold))
                .foregroundStyle(KountColors.accentGreen)
        }
        .padding(.vertical, 10)
    }

    // MARK: - Purchase

    private var purchaseSection: some View {
        VStack(spacing: 12) {
            if purchaseManager.isPro {
                HStack(spacing: 8) {
                    Image(systemName: "checkmark.circle.fill")
                        .foregroundStyle(KountColors.accentGreen)
                    Text("Kountr Pro Unlocked")
                        .font(KountFonts.title)
                        .foregroundStyle(KountColors.accentGreen)
                }
                .padding(.vertical, 16)
            } else {
                unlockButton

                if purchaseManager.product == nil && !purchaseManager.isLoading {
                    Button {
                        Task { await purchaseManager.loadProducts() }
                    } label: {
                        Label("Reload Product", systemImage: "arrow.clockwise")
                            .font(KountFonts.label)
                            .foregroundStyle(KountColors.accentYellow)
                    }
                }

                Button {
                    Task { await purchaseManager.restore() }
                } label: {
                    Text("Restore Purchase")
                        .font(KountFonts.label)
                        .foregroundStyle(KountColors.textSecondary)
                }

                if let error = purchaseManager.errorMessage {
                    Text(error)
                        .font(KountFonts.caption)
                        .foregroundStyle(KountColors.accentRed)
                        .multilineTextAlignment(.center)
                }

                if purchaseManager.product == nil && purchaseManager.errorMessage == nil && !purchaseManager.isLoading {
                    Text("Product not available yet. In App Store Connect, the In-App Purchase must be in “Ready to Submit” state and you need to be signed in with a Sandbox Apple Account (Settings → Developer → Sandbox Apple Account).")
                        .font(KountFonts.caption)
                        .foregroundStyle(KountColors.textTertiary)
                        .multilineTextAlignment(.center)
                }
            }
        }
    }

    private var unlockButton: some View {
        let isDisabled = purchaseManager.isLoading || purchaseManager.product == nil
        return Button {
            Task { await purchaseManager.purchase() }
        } label: {
            HStack {
                if purchaseManager.isLoading {
                    ProgressView().tint(.black)
                } else {
                    Text("Unlock Kountr Pro")
                        .font(KountFonts.title)
                    if let product = purchaseManager.product {
                        Text("— \(product.displayPrice)")
                            .font(KountFonts.title)
                    }
                }
            }
            .foregroundStyle(.black)
            .frame(maxWidth: .infinity)
            .padding(.vertical, 16)
            .background(isDisabled ? KountColors.accentGreen.opacity(0.35) : KountColors.accentGreen)
            .clipShape(RoundedRectangle(cornerRadius: 14))
        }
        .disabled(isDisabled)
    }
}
