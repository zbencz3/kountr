import Foundation
import SwiftData

@MainActor
@Observable
final class EventDetailViewModel {
    private let modelContext: ModelContext
    private var store: EventStore
    let event: TrackedEvent

    enum ChartPeriod: String, CaseIterable, Identifiable {
        case week = "Week"
        case month = "Month"
        var id: String { rawValue }
    }

    var chartPeriod: ChartPeriod = .week

    private let now: () -> Date
    private let calendar: Calendar

    init(event: TrackedEvent, modelContext: ModelContext, now: @escaping () -> Date, calendar: Calendar) {
        self.event = event
        self.modelContext = modelContext
        self.store = EventStore(modelContext: modelContext)
        self.now = now
        self.calendar = calendar
    }

    var sortedOccurrences: [Occurrence] {
        event.occurrenceList.sorted { $0.timestamp > $1.timestamp }
    }

    var totalCount: Int { event.occurrenceList.count }

    var firstOccurrence: Date? {
        event.occurrenceList.map(\.timestamp).min()
    }

    var lastOccurrence: Date? {
        event.occurrenceList.map(\.timestamp).max()
    }

    var averagePerWeek: Double {
        guard let first = firstOccurrence else { return 0 }
        let weeks = max(1, now().timeIntervalSince(first) / (7 * 86400))
        return Double(totalCount) / weeks
    }

    var currentStreak: Int {
        computeStreak()
    }

    var longestStreak: Int {
        computeLongestStreak()
    }

    struct ChartDataPoint: Identifiable {
        let id = UUID()
        let label: String
        let count: Int
    }

    struct CumulativeDataPoint: Identifiable {
        let id = UUID()
        let date: Date
        let count: Int
    }

    func barChartData() -> [ChartDataPoint] {
        let occurrences = event.occurrenceList.sorted { $0.timestamp < $1.timestamp }
        guard !occurrences.isEmpty else { return [] }

        var buckets: [Date: Int] = [:]

        for occ in occurrences {
            let key: Date
            switch chartPeriod {
            case .week:
                key = occ.timestamp.startOfWeek(using: calendar)
            case .month:
                key = occ.timestamp.startOfMonth(using: calendar)
            }
            buckets[key, default: 0] += 1
        }

        return buckets.sorted { $0.key < $1.key }.map { (date, count) in
            let label: String
            switch chartPeriod {
            case .week: label = date.weekLabel
            case .month: label = date.monthLabel
            }
            return ChartDataPoint(label: label, count: count)
        }
    }

    func dailyOccurrenceCounts() -> [Date: Int] {
        var buckets: [Date: Int] = [:]
        for occ in event.occurrenceList {
            let day = calendar.startOfDay(for: occ.timestamp)
            buckets[day, default: 0] += 1
        }
        return buckets
    }

    func cumulativeChartData() -> [CumulativeDataPoint] {
        let sorted = event.occurrenceList.sorted { $0.timestamp < $1.timestamp }
        return sorted.enumerated().map { (index, occ) in
            CumulativeDataPoint(date: occ.timestamp, count: index + 1)
        }
    }

    func deleteOccurrence(_ occurrence: Occurrence) {
        store.deleteOccurrence(occurrence)
    }

    var isPinned: Bool { event.isPinned }

    func togglePin() async {
        if event.isPinned {
            await LiveActivityManager.shared.unpin(event: event, in: modelContext)
        } else {
            await LiveActivityManager.shared.pin(event: event, in: modelContext)
        }
    }

    // MARK: - Streak Calculation

    private func computeStreak() -> Int {
        let days = Set(event.occurrenceList.map { calendar.startOfDay(for: $0.timestamp) })
            .sorted(by: >)
        guard !days.isEmpty else { return 0 }

        let today = calendar.startOfDay(for: now())
        guard days.first == today || days.first == calendar.date(byAdding: .day, value: -1, to: today) else {
            return 0
        }

        var streak = 1
        for i in 1..<days.count {
            let expected = calendar.date(byAdding: .day, value: -1, to: days[i - 1])!
            if calendar.isDate(days[i], inSameDayAs: expected) {
                streak += 1
            } else {
                break
            }
        }
        return streak
    }

    private func computeLongestStreak() -> Int {
        let days = Set(event.occurrenceList.map { calendar.startOfDay(for: $0.timestamp) })
            .sorted()
        guard !days.isEmpty else { return 0 }

        var longest = 1
        var current = 1
        for i in 1..<days.count {
            let expected = calendar.date(byAdding: .day, value: 1, to: days[i - 1])!
            if calendar.isDate(days[i], inSameDayAs: expected) {
                current += 1
                longest = max(longest, current)
            } else {
                current = 1
            }
        }
        return longest
    }
}
