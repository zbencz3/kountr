import SwiftUI
import UniformTypeIdentifiers

struct SettingsView: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(PurchaseManager.self) private var purchaseManager
    let viewModel: EventListViewModel?

    @State private var showExportSheet = false
    @State private var showPaywall = false
    @State private var exportURL: URL?

    var body: some View {
        NavigationStack {
            ZStack {
                KountColors.background.ignoresSafeArea()

                ScrollView {
                    VStack(spacing: 16) {
                        proSection
                        dataSection
                        aboutSection
                    }
                    .padding(16)
                }
            }
            .navigationTitle("Settings")
            .navigationBarTitleDisplayMode(.inline)
            .toolbarColorScheme(.dark, for: .navigationBar)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                        .foregroundStyle(KountColors.accentGreen)
                }
            }
            .sheet(isPresented: $showPaywall) {
                ProPaywallView()
            }
            .sheet(isPresented: $showExportSheet) {
                if let url = exportURL {
                    ShareLink(item: url)
                }
            }
        }
    }

    // MARK: - Pro

    private var proSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("KOUNTR PRO")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)

            if purchaseManager.isPro {
                HStack {
                    Image(systemName: "checkmark.seal.fill")
                        .foregroundStyle(KountColors.accentGreen)
                    Text("Pro Unlocked")
                        .font(KountFonts.body)
                        .foregroundStyle(KountColors.accentGreen)
                    Spacer()
                }
                .padding(16)
                .background(KountColors.cardBackground)
                .clipShape(RoundedRectangle(cornerRadius: 12))
                .overlay(
                    RoundedRectangle(cornerRadius: 12)
                        .stroke(KountColors.accentGreen.opacity(0.3), lineWidth: 0.5)
                )
            } else {
                Button { showPaywall = true } label: {
                    HStack {
                        Image(systemName: "star.circle.fill")
                            .foregroundStyle(KountColors.accentYellow)
                        Text("Upgrade to Pro")
                            .font(KountFonts.body)
                            .foregroundStyle(KountColors.textPrimary)
                        Spacer()
                        ProBadge()
                        Image(systemName: "chevron.right")
                            .font(.system(size: 12))
                            .foregroundStyle(KountColors.textTertiary)
                    }
                    .padding(16)
                    .background(KountColors.cardBackground)
                    .clipShape(RoundedRectangle(cornerRadius: 12))
                    .overlay(
                        RoundedRectangle(cornerRadius: 12)
                            .stroke(KountColors.accentYellow.opacity(0.3), lineWidth: 1)
                    )
                }
            }
        }
    }

    // MARK: - Data

    private var dataSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("DATA")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)

            Button {
                if purchaseManager.isPro {
                    exportData()
                } else {
                    showPaywall = true
                }
            } label: {
                HStack {
                    Image(systemName: "square.and.arrow.up")
                        .foregroundStyle(KountColors.accentGreen)
                    Text("Export Data (JSON)")
                        .font(KountFonts.body)
                        .foregroundStyle(KountColors.textPrimary)
                    Spacer()
                    if !purchaseManager.isPro {
                        ProBadge()
                    }
                    Image(systemName: "chevron.right")
                        .font(.system(size: 12))
                        .foregroundStyle(KountColors.textTertiary)
                }
                .padding(16)
                .background(KountColors.cardBackground)
                .clipShape(RoundedRectangle(cornerRadius: 12))
                .overlay(
                    RoundedRectangle(cornerRadius: 12)
                        .stroke(KountColors.cardBorder, lineWidth: 0.5)
                )
            }
        }
    }

    // MARK: - About

    private var aboutSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("ABOUT")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)

            VStack(spacing: 0) {
                settingsRow(icon: "info.circle", title: "Version", value: appVersion)
                Divider().background(KountColors.cardBorder)
                settingsRow(icon: "hammer", title: "Build", value: buildNumber)
            }
            .background(KountColors.cardBackground)
            .clipShape(RoundedRectangle(cornerRadius: 12))
            .overlay(
                RoundedRectangle(cornerRadius: 12)
                    .stroke(KountColors.cardBorder, lineWidth: 0.5)
            )
        }
    }

    private func settingsRow(icon: String, title: String, value: String) -> some View {
        HStack {
            Image(systemName: icon)
                .foregroundStyle(KountColors.accentGreen)
                .frame(width: 24)
            Text(title)
                .font(KountFonts.body)
                .foregroundStyle(KountColors.textPrimary)
            Spacer()
            Text(value)
                .font(KountFonts.stat)
                .foregroundStyle(KountColors.textSecondary)
        }
        .padding(16)
    }

    // MARK: - Helpers

    private var appVersion: String {
        Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0"
    }

    private var buildNumber: String {
        Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "1"
    }

    private func exportData() {
        guard let data = viewModel?.exportJSON() else { return }
        let tempURL = FileManager.default.temporaryDirectory.appendingPathComponent("kountr-export.json")
        try? data.write(to: tempURL)
        exportURL = tempURL
        showExportSheet = true
    }
}
