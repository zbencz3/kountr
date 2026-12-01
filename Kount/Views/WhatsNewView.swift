import SwiftUI

/// The list of changes that have shipped, newest first.
struct WhatsNewView: View {
    let entries: [WhatsNewEntry]

    init(entries: [WhatsNewEntry] = WhatsNew.bundled()) {
        self.entries = entries
    }

    var body: some View {
        ZStack {
            KountColors.background.ignoresSafeArea()

            ScrollView {
                LazyVStack(spacing: 12) {
                    ForEach(entries) { entry in
                        row(entry)
                    }
                }
                .padding(16)
            }
        }
        .navigationTitle("What's New")
        .navigationBarTitleDisplayMode(.inline)
        .toolbarColorScheme(.dark, for: .navigationBar)
    }

    private func row(_ entry: WhatsNewEntry) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(WhatsNew.displayDate(entry))
                    .font(KountFonts.metadata.monospaced())
                    .foregroundStyle(KountColors.textSecondary)
                Spacer()
                if let issue = entry.issue {
                    Text("#\(issue)")
                        .font(KountFonts.metadata.monospaced())
                        .foregroundStyle(KountColors.accentGreen)
                        .accessibilityLabel("Issue \(issue)")
                }
            }
            Text(entry.title)
                .font(KountFonts.cardTitle)
                .foregroundStyle(KountColors.textPrimary)
            Text(entry.detail)
                .font(KountFonts.caption)
                .foregroundStyle(KountColors.textSecondary)
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(16)
        .background(KountColors.cardBackground)
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(
            RoundedRectangle(cornerRadius: 12)
                .stroke(KountColors.cardBorder, lineWidth: 0.5)
        )
        .accessibilityElement(children: .combine)
    }
}
