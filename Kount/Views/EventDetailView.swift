import SwiftUI
import SwiftData

struct EventDetailView: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(PurchaseManager.self) private var purchaseManager
    @State private var viewModel: EventDetailViewModel
    @State private var showPaywall = false

    init(event: TrackedEvent, modelContext: ModelContext) {
        _viewModel = State(initialValue: EventDetailViewModel(event: event, modelContext: modelContext, now: { Date() }, calendar: .current))
    }

    var body: some View {
        NavigationStack {
            ZStack {
                KountColors.background.ignoresSafeArea()

                ScrollView {
                    VStack(spacing: 20) {
                        headerSection
                        if let notes = viewModel.event.details, !notes.isEmpty {
                            detailsSection(text: notes)
                        }
                        if purchaseManager.isPro {
                            chartSection
                            contributionGridSection
                            statsSection
                        } else {
                            lockedSection
                        }
                        historySection
                    }
                    .padding(16)
                }
            }
            .navigationTitle(viewModel.event.name)
            .navigationBarTitleDisplayMode(.inline)
            .toolbarColorScheme(.dark, for: .navigationBar)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button {
                        Task { await viewModel.togglePin() }
                    } label: {
                        Image(systemName: viewModel.isPinned ? "pin.fill" : "pin")
                            .foregroundStyle(viewModel.isPinned ? KountColors.accentYellow : KountColors.textSecondary)
                    }
                    .accessibilityLabel(viewModel.isPinned ? "Unpin from Lock Screen" : "Pin to Lock Screen")
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                        .foregroundStyle(KountColors.accentGreen)
                }
            }
            .sheet(isPresented: $showPaywall) {
                ProPaywallView()
            }
        }
    }

    // MARK: - Header

    private var headerSection: some View {
        HStack(spacing: 16) {
            Image(systemName: viewModel.event.iconName)
                .font(.system(size: 32))
                .foregroundStyle(viewModel.event.color)
                .frame(width: 56, height: 56)
                .background(viewModel.event.color.opacity(0.15))
                .clipShape(RoundedRectangle(cornerRadius: 14))

            VStack(alignment: .leading, spacing: 4) {
                Text(viewModel.event.name)
                    .font(KountFonts.titleLarge)
                    .foregroundStyle(KountColors.textPrimary)

                if let subtitle = viewModel.event.subtitle, !subtitle.isEmpty {
                    Text(subtitle)
                        .font(KountFonts.subtitle)
                        .foregroundStyle(KountColors.textSecondary)
                }
            }

            Spacer()

            Text("\(viewModel.totalCount)")
                .font(KountFonts.countLarge)
                .foregroundStyle(KountColors.accentGreen)
        }
        .padding(16)
        .background(KountColors.cardBackground)
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(
            RoundedRectangle(cornerRadius: 12)
                .stroke(KountColors.cardBorder, lineWidth: 0.5)
        )
    }

    // MARK: - Details

    private func detailsSection(text: String) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("DETAILS")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)
            Text(text)
                .font(KountFonts.body)
                .foregroundStyle(KountColors.textPrimary)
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
    }

    private var contributionGridSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Past Year")
                .font(KountFonts.title)
                .foregroundStyle(KountColors.textPrimary)

            ContributionGrid(
                dailyCounts: viewModel.dailyOccurrenceCounts(),
                accentColor: viewModel.event.color
            )
        }
        .padding(16)
        .background(KountColors.cardBackground)
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(
            RoundedRectangle(cornerRadius: 12)
                .stroke(KountColors.cardBorder, lineWidth: 0.5)
        )
    }

    // MARK: - Locked (Free tier)

    private var lockedSection: some View {
        Button { showPaywall = true } label: {
            VStack(spacing: 12) {
                Image(systemName: "chart.bar.fill")
                    .font(.system(size: 28))
                    .foregroundStyle(KountColors.accentYellow)

                Text("Charts & Statistics")
                    .font(KountFonts.title)
                    .foregroundStyle(KountColors.textPrimary)

                Text("Unlock with Kountr Pro to see activity graphs, streaks, and averages")
                    .font(KountFonts.caption)
                    .foregroundStyle(KountColors.textSecondary)
                    .multilineTextAlignment(.center)

                HStack(spacing: 4) {
                    ProBadge()
                    Text("Unlock")
                        .font(KountFonts.label)
                        .foregroundStyle(KountColors.accentYellow)
                }
                .padding(.top, 4)
            }
            .padding(24)
            .frame(maxWidth: .infinity)
            .background(KountColors.cardBackground)
            .clipShape(RoundedRectangle(cornerRadius: 12))
            .overlay(
                RoundedRectangle(cornerRadius: 12)
                    .stroke(KountColors.accentYellow.opacity(0.3), lineWidth: 1)
            )
        }
        .buttonStyle(.plain)
    }

    // MARK: - Charts

    private var chartSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Activity")
                    .font(KountFonts.title)
                    .foregroundStyle(KountColors.textPrimary)

                Spacer()

                Picker("Period", selection: $viewModel.chartPeriod) {
                    ForEach(EventDetailViewModel.ChartPeriod.allCases) { period in
                        Text(period.rawValue).tag(period)
                    }
                }
                .pickerStyle(.segmented)
                .frame(width: 160)
            }

            OccurrenceBarChart(data: viewModel.barChartData())

            Text("Cumulative")
                .font(KountFonts.title)
                .foregroundStyle(KountColors.textPrimary)
                .padding(.top, 8)

            CumulativeLineChart(data: viewModel.cumulativeChartData())
        }
        .padding(16)
        .background(KountColors.cardBackground)
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(
            RoundedRectangle(cornerRadius: 12)
                .stroke(KountColors.cardBorder, lineWidth: 0.5)
        )
    }

    // MARK: - Stats

    private var statsSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Statistics")
                .font(KountFonts.title)
                .foregroundStyle(KountColors.textPrimary)

            StatsCard(
                totalCount: viewModel.totalCount,
                firstOccurrence: viewModel.firstOccurrence,
                lastOccurrence: viewModel.lastOccurrence,
                averagePerWeek: viewModel.averagePerWeek,
                currentStreak: viewModel.currentStreak,
                longestStreak: viewModel.longestStreak
            )
        }
    }

    // MARK: - History

    private var historySection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("History")
                .font(KountFonts.title)
                .foregroundStyle(KountColors.textPrimary)

            if viewModel.sortedOccurrences.isEmpty {
                Text("No occurrences yet")
                    .font(KountFonts.caption)
                    .foregroundStyle(KountColors.textTertiary)
                    .frame(maxWidth: .infinity, alignment: .center)
                    .padding(.vertical, 24)
            } else {
                historyList
            }
        }
    }

    private var historyList: some View {
        List {
            ForEach(viewModel.sortedOccurrences, id: \.id) { occurrence in
                historyRow(occurrence: occurrence)
                    .listRowBackground(KountColors.cardBackground)
                    .listRowSeparatorTint(KountColors.cardBorder)
                    .listRowInsets(EdgeInsets(top: 10, leading: 16, bottom: 10, trailing: 16))
                    .swipeActions(edge: .trailing, allowsFullSwipe: true) {
                        Button(role: .destructive) {
                            viewModel.deleteOccurrence(occurrence)
                        } label: {
                            Label("Delete", systemImage: "trash")
                        }
                    }
                    .contextMenu {
                        Button(role: .destructive) {
                            viewModel.deleteOccurrence(occurrence)
                        } label: {
                            Label("Delete", systemImage: "trash")
                        }
                    }
            }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .scrollDisabled(true)
        .frame(height: CGFloat(viewModel.sortedOccurrences.count) * 44)
        .background(KountColors.cardBackground)
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(
            RoundedRectangle(cornerRadius: 12)
                .stroke(KountColors.cardBorder, lineWidth: 0.5)
        )
    }

    private func historyRow(occurrence: Occurrence) -> some View {
        HStack {
            Image(systemName: "circle.fill")
                .font(.system(size: 6))
                .foregroundStyle(viewModel.event.color)
            Text(occurrence.timestamp.shortDateString)
                .font(KountFonts.body)
                .foregroundStyle(KountColors.textPrimary)
            Spacer()
            Text(occurrence.timestamp.relativeString)
                .font(KountFonts.caption)
                .foregroundStyle(KountColors.textSecondary)
        }
    }
}
