import WidgetKit
import SwiftUI
import SwiftData

// MARK: - Timeline Entry

struct KountEntry: TimelineEntry {
    let date: Date
    let events: [WidgetEvent]
    let isPro: Bool

    static let placeholder = KountEntry(date: .now, events: [
        WidgetEvent(id: UUID(), name: "Coffee", iconName: "cup.and.saucer.fill", colorHex: "#FF9500", count: 42, todayCount: 3, last7Days: [2, 4, 1, 5, 3, 2, 3]),
        WidgetEvent(id: UUID(), name: "Workout", iconName: "figure.run", colorHex: "#34C759", count: 15, todayCount: 1, last7Days: [0, 1, 2, 1, 0, 2, 1]),
        WidgetEvent(id: UUID(), name: "Reading", iconName: "book.fill", colorHex: "#007AFF", count: 8, todayCount: 0, last7Days: [0, 1, 0, 2, 1, 1, 0]),
    ], isPro: true)

    static let empty = KountEntry(date: .now, events: [], isPro: false)
}

struct WidgetEvent: Identifiable {
    let id: UUID
    let name: String
    let iconName: String
    let colorHex: String
    let count: Int
    let todayCount: Int
    let last7Days: [Int]

    var color: Color { Color(hex: colorHex) ?? .green }
}

// MARK: - Provider

struct KountProvider: TimelineProvider {
    func placeholder(in context: Context) -> KountEntry { .placeholder }

    func getSnapshot(in context: Context, completion: @escaping @Sendable (KountEntry) -> Void) {
        if context.isPreview {
            completion(.placeholder)
            return
        }
        Task { @Sendable in
            completion(await fetchEntry())
        }
    }

    func getTimeline(in context: Context, completion: @escaping @Sendable (Timeline<KountEntry>) -> Void) {
        Task { @Sendable in
            let entry = await fetchEntry()
            let timeline = Timeline(entries: [entry], policy: .after(.now.addingTimeInterval(3600)))
            completion(timeline)
        }
    }

    private func fetchEntry() async -> KountEntry {
        do {
            let container = try SharedModelContainer.create(cloudKit: false)
            let context = ModelContext(container)
            let descriptor = FetchDescriptor<TrackedEvent>(sortBy: [SortDescriptor(\.sortOrder)])
            let events = try context.fetch(descriptor)
            let isPro = UserDefaults(suiteName: "group.com.isylva.kount")?.bool(forKey: "is_pro_unlocked") ?? false
            return KountEntry(date: .now, events: events.map(Self.widgetEvent(from:)), isPro: isPro)
        } catch {
            return .empty
        }
    }

    private static func widgetEvent(from event: TrackedEvent) -> WidgetEvent {
        let calendar = Calendar.current
        let today = calendar.startOfDay(for: .now)
        let timestamps = event.occurrenceList.map(\.timestamp)
        let todayCount = timestamps.filter { calendar.isDate($0, inSameDayAs: today) }.count

        var buckets = Array(repeating: 0, count: 7)
        for ts in timestamps {
            let dayStart = calendar.startOfDay(for: ts)
            guard let diff = calendar.dateComponents([.day], from: dayStart, to: today).day,
                  (0..<7).contains(diff)
            else { continue }
            buckets[6 - diff] += 1
        }

        return WidgetEvent(
            id: event.id,
            name: event.name,
            iconName: event.iconName,
            colorHex: event.colorHex,
            count: event.totalCount,
            todayCount: todayCount,
            last7Days: buckets
        )
    }
}

// MARK: - Small Widget View

struct KountSmallWidgetView: View {
    let entry: KountEntry

    private let green = Color(red: 0, green: 1, blue: 0.5)

    var body: some View {
        if let event = entry.events.first {
            VStack(spacing: 8) {
                Image(systemName: event.iconName)
                    .font(.system(size: 24))
                    .foregroundStyle(event.color)

                Text(event.name)
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(.white)
                    .lineLimit(1)

                Text("\(event.count)")
                    .font(.system(size: 32, weight: .black, design: .monospaced))
                    .foregroundStyle(green)
            }
        } else {
            VStack(spacing: 4) {
                Image(systemName: "plus.circle.dashed")
                    .font(.system(size: 24))
                    .foregroundStyle(.secondary)
                Text("Add events\nin Kount")
                    .font(.system(size: 11))
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
            }
        }
    }
}

// MARK: - Medium Widget View

struct KountMediumWidgetView: View {
    let entry: KountEntry

    private let green = Color(red: 0, green: 1, blue: 0.5)

    var body: some View {
        if entry.events.isEmpty {
            HStack {
                Spacer()
                VStack(spacing: 4) {
                    Image(systemName: "plus.circle.dashed")
                        .font(.system(size: 24))
                        .foregroundStyle(.secondary)
                    Text("Add events in Kount")
                        .font(.system(size: 13))
                        .foregroundStyle(.secondary)
                }
                Spacer()
            }
        } else if !entry.isPro {
            VStack(spacing: 8) {
                Image(systemName: "star.circle.fill")
                    .font(.system(size: 24))
                    .foregroundStyle(.yellow)
                Text("Upgrade to Kountr Pro")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(.white)
                Text("Unlock multi-event widget")
                    .font(.system(size: 11))
                    .foregroundStyle(.secondary)
            }
        } else {
            VStack(spacing: 6) {
                ForEach(entry.events.prefix(3)) { event in
                    HStack(spacing: 8) {
                        Image(systemName: event.iconName)
                            .font(.system(size: 14))
                            .foregroundStyle(event.color)
                            .frame(width: 24)

                        Text(event.name)
                            .font(.system(size: 13, weight: .medium))
                            .foregroundStyle(.white)
                            .lineLimit(1)

                        Spacer()

                        Text("\(event.count)")
                            .font(.system(size: 18, weight: .bold))
                            .foregroundStyle(green)

                        Button(intent: IncrementEventIntent(eventID: event.id.uuidString)) {
                            Image(systemName: "plus.circle.fill")
                                .font(.system(size: 22))
                                .foregroundStyle(green)
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
        }
    }
}

// MARK: - Lock Screen (Accessory) Views

struct KountAccessoryInlineView: View {
    let entry: KountEntry

    var body: some View {
        if let event = entry.events.first {
            Text("\(event.name) · \(event.count)")
        } else {
            Text("Kountr")
        }
    }
}

struct KountAccessoryCircularView: View {
    let entry: KountEntry

    var body: some View {
        if let event = entry.events.first {
            ZStack {
                AccessoryWidgetBackground()
                VStack(spacing: 0) {
                    Image(systemName: event.iconName)
                        .font(.system(size: 11))
                    Text("\(event.todayCount)")
                        .font(.system(size: 16, weight: .bold, design: .rounded))
                        .contentTransition(.numericText())
                }
            }
            .widgetAccentable()
        } else {
            Image(systemName: "plus.circle.dashed")
        }
    }
}

struct KountAccessoryRectangularView: View {
    let entry: KountEntry

    var body: some View {
        if let event = entry.events.first {
            HStack(spacing: 6) {
                Image(systemName: event.iconName)
                    .font(.system(size: 14))
                    .widgetAccentable()

                VStack(alignment: .leading, spacing: 1) {
                    Text(event.name)
                        .font(.system(size: 13, weight: .semibold))
                        .lineLimit(1)
                    Text("\(event.count) total · \(event.todayCount) today")
                        .font(.system(size: 11))
                        .foregroundStyle(.secondary)
                }

                Spacer(minLength: 0)

                Sparkline(values: event.last7Days)
                    .frame(width: 36, height: 20)
                    .widgetAccentable()
            }
        } else {
            Text("Add events in Kountr")
        }
    }
}

struct Sparkline: View {
    let values: [Int]

    var body: some View {
        GeometryReader { geo in
            let maxValue = max(values.max() ?? 1, 1)
            let step = values.count > 1 ? geo.size.width / CGFloat(values.count - 1) : 0
            Path { path in
                for (index, value) in values.enumerated() {
                    let x = CGFloat(index) * step
                    let normalized = CGFloat(value) / CGFloat(maxValue)
                    let y = geo.size.height - (normalized * geo.size.height)
                    if index == 0 {
                        path.move(to: CGPoint(x: x, y: y))
                    } else {
                        path.addLine(to: CGPoint(x: x, y: y))
                    }
                }
            }
            .stroke(lineWidth: 1.5)
        }
    }
}

// MARK: - Widget Configurations

struct KountSingleWidget: Widget {
    let kind = "KountSingleWidget"

    var body: some WidgetConfiguration {
        StaticConfiguration(kind: kind, provider: KountProvider()) { entry in
            widgetView(for: entry)
        }
        .configurationDisplayName("Single Counter")
        .description("Track one event at a glance.")
        .supportedFamilies([.systemSmall, .accessoryInline, .accessoryCircular, .accessoryRectangular])
    }

    @ViewBuilder
    private func widgetView(for entry: KountEntry) -> some View {
        SingleWidgetRoot(entry: entry)
    }
}

struct SingleWidgetRoot: View {
    @Environment(\.widgetFamily) private var family
    let entry: KountEntry

    var body: some View {
        switch family {
        case .accessoryInline:
            KountAccessoryInlineView(entry: entry)
                .containerBackground(.clear, for: .widget)
        case .accessoryCircular:
            KountAccessoryCircularView(entry: entry)
                .containerBackground(.clear, for: .widget)
        case .accessoryRectangular:
            KountAccessoryRectangularView(entry: entry)
                .containerBackground(.clear, for: .widget)
        default:
            KountSmallWidgetView(entry: entry)
                .containerBackground(for: .widget) {
                    Color(red: 0.05, green: 0.05, blue: 0.05)
                }
        }
    }
}

struct KountMultiWidget: Widget {
    let kind = "KountMultiWidget"

    var body: some WidgetConfiguration {
        StaticConfiguration(kind: kind, provider: KountProvider()) { entry in
            KountMediumWidgetView(entry: entry)
                .containerBackground(for: .widget) {
                    Color(red: 0.05, green: 0.05, blue: 0.05)
                }
        }
        .configurationDisplayName("Counter Dashboard")
        .description("Track multiple events with quick increment.")
        .supportedFamilies([.systemMedium])
    }
}
