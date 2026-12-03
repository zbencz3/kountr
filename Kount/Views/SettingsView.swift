import SwiftUI
import UniformTypeIdentifiers

struct SettingsView: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(PurchaseManager.self) private var purchaseManager
    let viewModel: EventListViewModel?

    @AppStorage(Haptics.enabledKey) private var hapticsEnabled = true
    @State private var showExportSheet = false
    @State private var showPaywall = false
    @State private var exportURL: URL?
    @State private var showImporter = false
    @State private var importMessage: String?

    var body: some View {
        NavigationStack {
            ZStack {
                KountColors.background.ignoresSafeArea()

                ScrollView {
                    VStack(spacing: 16) {
                        proSection
                        privacySection
                        feedbackSection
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
                    ActivityShareSheet(items: [url])
                }
            }
            .fileImporter(
                isPresented: $showImporter,
                allowedContentTypes: [.commaSeparatedText, .plainText]
            ) { result in
                handleImport(result: result)
            }
            .alert("Import", isPresented: Binding(
                get: { importMessage != nil },
                set: { if !$0 { importMessage = nil } }
            )) {
                Button("OK") { importMessage = nil }
            } message: {
                Text(importMessage ?? "")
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

    // MARK: - Privacy

    private var privacySection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("PRIVACY")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)

            let biometrics = BiometricsManager.shared
            let iconName = biometrics.biometricType == "Face ID" ? "faceid" : biometrics.biometricType == "Touch ID" ? "touchid" : "lock.fill"

            HStack {
                Image(systemName: iconName)
                    .foregroundStyle(KountColors.accentGreen)
                VStack(alignment: .leading, spacing: 2) {
                    HStack(spacing: 6) {
                        Text("Require \(biometrics.biometricType)")
                            .font(KountFonts.body)
                            .foregroundStyle(KountColors.textPrimary)
                        if !purchaseManager.isPro { ProBadge() }
                    }
                    Text(privacyHint(available: biometrics.isBiometricsAvailable))
                        .font(KountFonts.caption)
                        .foregroundStyle(KountColors.textSecondary)
                }
                Spacer()
                if purchaseManager.isPro {
                    Toggle("", isOn: Binding(
                        get: { biometrics.isEnabled },
                        set: { newValue in
                            if newValue {
                                Task {
                                    let ok = await biometrics.authenticate(reason: "Enable \(biometrics.biometricType) lock")
                                    biometrics.isEnabled = ok
                                }
                            } else {
                                biometrics.isEnabled = false
                            }
                        }
                    ))
                    .tint(KountColors.accentGreen)
                    .disabled(!biometrics.isBiometricsAvailable)
                    .labelsHidden()
                } else {
                    Image(systemName: "chevron.right")
                        .font(.system(size: 12))
                        .foregroundStyle(KountColors.textTertiary)
                }
            }
            .padding(16)
            .background(KountColors.cardBackground)
            .clipShape(RoundedRectangle(cornerRadius: 12))
            .overlay(
                RoundedRectangle(cornerRadius: 12)
                    .stroke(KountColors.cardBorder, lineWidth: 0.5)
            )
            .contentShape(Rectangle())
            .onTapGesture {
                if !purchaseManager.isPro { showPaywall = true }
            }
        }
    }

    private func privacyHint(available: Bool) -> String {
        if !available { return "Not available on this device" }
        return purchaseManager.isPro ? "Lock the app when backgrounded" : "Unlock with Pro to secure sensitive counters"
    }

    // MARK: - Feedback

    private var feedbackSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("FEEDBACK")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)

            HStack {
                Image(systemName: "iphone.radiowaves.left.and.right")
                    .foregroundStyle(KountColors.accentGreen)
                    .frame(width: 24)
                Text("Haptics")
                    .font(KountFonts.body)
                    .foregroundStyle(KountColors.textPrimary)
                Spacer()
                Toggle("Haptics", isOn: $hapticsEnabled)
                    .tint(KountColors.accentGreen)
                    .labelsHidden()
                    .accessibilityIdentifier("hapticsToggle")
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

    // MARK: - Data

    private var dataSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("DATA")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)

            VStack(spacing: 0) {
                Button {
                    if purchaseManager.isPro { exportJSON() } else { showPaywall = true }
                } label: {
                    exportRow(title: "Export Data (JSON)", requiresPro: true)
                }
                Divider().background(KountColors.cardBorder)
                Button {
                    if purchaseManager.isPro { exportCSV() } else { showPaywall = true }
                } label: {
                    exportRow(title: "Export Data (CSV)", requiresPro: true)
                }
                Divider().background(KountColors.cardBorder)
                Button {
                    showImporter = true
                } label: {
                    importRow(title: "Import CSV")
                }
            }
            .background(KountColors.cardBackground)
            .clipShape(RoundedRectangle(cornerRadius: 12))
            .overlay(
                RoundedRectangle(cornerRadius: 12)
                    .stroke(KountColors.cardBorder, lineWidth: 0.5)
            )
        }
    }

    private func exportRow(title: String, requiresPro: Bool) -> some View {
        HStack {
            Image(systemName: "square.and.arrow.up")
                .foregroundStyle(KountColors.accentGreen)
            Text(title)
                .font(KountFonts.body)
                .foregroundStyle(KountColors.textPrimary)
            Spacer()
            if requiresPro && !purchaseManager.isPro {
                ProBadge()
            }
            Image(systemName: "chevron.right")
                .font(.system(size: 12))
                .foregroundStyle(KountColors.textTertiary)
        }
        .padding(16)
    }

    private func importRow(title: String) -> some View {
        HStack {
            Image(systemName: "square.and.arrow.down")
                .foregroundStyle(KountColors.accentGreen)
            Text(title)
                .font(KountFonts.body)
                .foregroundStyle(KountColors.textPrimary)
            Spacer()
            Image(systemName: "chevron.right")
                .font(.system(size: 12))
                .foregroundStyle(KountColors.textTertiary)
        }
        .padding(16)
    }

    // MARK: - About

    private var aboutSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("ABOUT")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)

            VStack(spacing: 0) {
                NavigationLink {
                    WhatsNewView()
                } label: {
                    HStack {
                        Image(systemName: "sparkles")
                            .foregroundStyle(KountColors.accentGreen)
                            .frame(width: 24)
                        Text("What's New")
                            .font(KountFonts.body)
                            .foregroundStyle(KountColors.textPrimary)
                        Spacer()
                        Image(systemName: "chevron.right")
                            .font(.system(size: 12))
                            .foregroundStyle(KountColors.textTertiary)
                    }
                    .padding(16)
                    .contentShape(Rectangle())
                }
                .accessibilityIdentifier("whatsNewRow")
                Divider().background(KountColors.cardBorder)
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

    private func exportJSON() {
        guard let data = viewModel?.exportJSON() else { return }
        writeExport(data: data, filename: "kountr-export.json")
    }

    private func exportCSV() {
        guard let data = viewModel?.exportCSV() else { return }
        writeExport(data: data, filename: "kountr-export.csv")
    }

    private func writeExport(data: Data, filename: String) {
        let tempURL = FileManager.default.temporaryDirectory.appendingPathComponent(filename)
        try? data.write(to: tempURL)
        exportURL = tempURL
        showExportSheet = true
    }

    private func handleImport(result: Result<URL, Error>) {
        switch result {
        case .success(let url):
            let accessed = url.startAccessingSecurityScopedResource()
            defer { if accessed { url.stopAccessingSecurityScopedResource() } }
            do {
                let data = try Data(contentsOf: url)
                let created = try viewModel?.importCSV(data: data) ?? 0
                importMessage = created == 0 ? "Updated existing events." : "Imported \(created) new event\(created == 1 ? "" : "s")."
            } catch {
                importMessage = "Import failed: \(error.localizedDescription)"
            }
        case .failure(let error):
            importMessage = "Import failed: \(error.localizedDescription)"
        }
    }
}
