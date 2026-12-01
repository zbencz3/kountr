import Foundation
import SwiftUI

/// A flattened, value-type snapshot of one event for the widget timeline.
/// Lives in `Shared/` so the app's test target can exercise the mapping.
struct WidgetEvent: Identifiable {
    let id: UUID
    let name: String
    let iconName: String
    let colorHex: String
    let count: Int
    let todayCount: Int
    /// Occurrences per day for the 7 days ending today, oldest first.
    let last7Days: [Int]

    var color: Color { Color(hex: colorHex) ?? .green }
}

extension WidgetEvent {
    init(event: TrackedEvent, now: Date, calendar: Calendar) {
        let today = calendar.startOfDay(for: now)
        let timestamps = event.occurrenceList.map(\.timestamp)

        var buckets = Array(repeating: 0, count: 7)
        for timestamp in timestamps {
            let dayStart = calendar.startOfDay(for: timestamp)
            guard let diff = calendar.dateComponents([.day], from: dayStart, to: today).day,
                  (0..<7).contains(diff)
            else { continue }
            buckets[6 - diff] += 1
        }

        self.init(
            id: event.id,
            name: event.name,
            iconName: event.iconName,
            colorHex: event.colorHex,
            count: event.totalCount,
            todayCount: timestamps.filter { calendar.isDate($0, inSameDayAs: today) }.count,
            last7Days: buckets
        )
    }
}
