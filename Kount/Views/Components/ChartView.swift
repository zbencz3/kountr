import SwiftUI
import Charts

struct OccurrenceBarChart: View {
    let data: [EventDetailViewModel.ChartDataPoint]

    var body: some View {
        if data.isEmpty {
            chartPlaceholder
        } else {
            Chart(data) { item in
                BarMark(
                    x: .value("Period", item.label),
                    y: .value("Count", item.count)
                )
                .foregroundStyle(KountColors.accentGreen)
                .cornerRadius(4)
            }
            .chartYAxis {
                AxisMarks(position: .leading) { _ in
                    AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5))
                        .foregroundStyle(KountColors.cardBorder)
                    AxisValueLabel()
                        .foregroundStyle(KountColors.textSecondary)
                }
            }
            .chartXAxis {
                AxisMarks { _ in
                    AxisValueLabel()
                        .foregroundStyle(KountColors.textSecondary)
                }
            }
            .frame(height: 200)
        }
    }

    private var chartPlaceholder: some View {
        VStack(spacing: 8) {
            Image(systemName: "chart.bar")
                .font(.system(size: 28))
                .foregroundStyle(KountColors.textTertiary)
            Text("Count this event to see it here")
                .font(KountFonts.caption)
                .foregroundStyle(KountColors.textTertiary)
        }
        .frame(height: 200)
        .frame(maxWidth: .infinity)
    }
}

struct CumulativeLineChart: View {
    let data: [EventDetailViewModel.CumulativeDataPoint]

    var body: some View {
        if data.isEmpty {
            EmptyView()
        } else {
            Chart(data) { item in
                LineMark(
                    x: .value("Date", item.date),
                    y: .value("Total", item.count)
                )
                .foregroundStyle(KountColors.accentYellow)
                .interpolationMethod(.monotone)

                AreaMark(
                    x: .value("Date", item.date),
                    y: .value("Total", item.count)
                )
                .foregroundStyle(
                    LinearGradient(
                        colors: [KountColors.accentYellow.opacity(0.2), .clear],
                        startPoint: .top,
                        endPoint: .bottom
                    )
                )
                .interpolationMethod(.monotone)
            }
            .chartYAxis {
                AxisMarks(position: .leading) { _ in
                    AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5))
                        .foregroundStyle(KountColors.cardBorder)
                    AxisValueLabel()
                        .foregroundStyle(KountColors.textSecondary)
                }
            }
            .chartXAxis {
                AxisMarks { _ in
                    AxisValueLabel()
                        .foregroundStyle(KountColors.textSecondary)
                }
            }
            .frame(height: 200)
        }
    }
}
