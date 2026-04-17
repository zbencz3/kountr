import SwiftUI

struct ContributionGrid: View {
    let dailyCounts: [Date: Int]
    let accentColor: Color

    private let columns = 53
    private let rows = 7
    private let spacing: CGFloat = 3

    var body: some View {
        let calendar = Calendar.current
        let today = calendar.startOfDay(for: Date())
        let todayWeekday = calendar.component(.weekday, from: today) - 1
        let daysBack = (columns - 1) * rows + todayWeekday
        guard let start = calendar.date(byAdding: .day, value: -daysBack, to: today) else {
            return AnyView(EmptyView())
        }

        let maxCount = max(dailyCounts.values.max() ?? 0, 1)

        return AnyView(
            GeometryReader { geo in
                let cellSize = max((geo.size.width - spacing * CGFloat(columns - 1)) / CGFloat(columns), 4)
                HStack(spacing: spacing) {
                    ForEach(0..<columns, id: \.self) { col in
                        VStack(spacing: spacing) {
                            ForEach(0..<rows, id: \.self) { row in
                                let offset = col * rows + row
                                let date = calendar.date(byAdding: .day, value: offset, to: start) ?? start
                                let count = dailyCounts[calendar.startOfDay(for: date)] ?? 0
                                let isFuture = date > today
                                RoundedRectangle(cornerRadius: 2)
                                    .fill(color(for: count, max: maxCount, isFuture: isFuture))
                                    .frame(width: cellSize, height: cellSize)
                            }
                        }
                    }
                }
            }
            .frame(height: CGFloat(rows) * 12 + CGFloat(rows - 1) * spacing)
        )
    }

    private func color(for count: Int, max: Int, isFuture: Bool) -> Color {
        if isFuture { return Color.clear }
        if count == 0 { return Color(white: 0.13) }
        let intensity = min(Double(count) / Double(max), 1.0)
        let level = min(Int(intensity * 3.99), 3)
        switch level {
        case 0: return accentColor.opacity(0.3)
        case 1: return accentColor.opacity(0.55)
        case 2: return accentColor.opacity(0.8)
        default: return accentColor
        }
    }
}
