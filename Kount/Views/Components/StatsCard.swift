import SwiftUI

struct StatsCard: View {
    let totalCount: Int
    let firstOccurrence: Date?
    let lastOccurrence: Date?
    let averagePerWeek: Double
    let currentStreak: Int
    let longestStreak: Int

    var body: some View {
        VStack(spacing: 0) {
            statsRow(label: "Total", value: "\(totalCount)")
            Divider().background(KountColors.cardBorder)
            statsRow(label: "First", value: firstOccurrence?.shortDateString ?? "—")
            Divider().background(KountColors.cardBorder)
            statsRow(label: "Last", value: lastOccurrence?.shortDateString ?? "—")
            Divider().background(KountColors.cardBorder)
            statsRow(label: "Avg/week", value: String(format: "%.1f", averagePerWeek))
            Divider().background(KountColors.cardBorder)
            statsRow(label: "Streak", value: "\(currentStreak)d")
            Divider().background(KountColors.cardBorder)
            statsRow(label: "Best streak", value: "\(longestStreak)d")
        }
        .padding(16)
        .background(KountColors.cardBackground)
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(
            RoundedRectangle(cornerRadius: 12)
                .stroke(KountColors.cardBorder, lineWidth: 0.5)
        )
    }

    private func statsRow(label: String, value: String) -> some View {
        HStack {
            Text(label)
                .font(KountFonts.label)
                .foregroundStyle(KountColors.textSecondary)
            Spacer()
            Text(value)
                .font(KountFonts.stat)
                .foregroundStyle(KountColors.textPrimary)
        }
        .padding(.vertical, 8)
    }
}
