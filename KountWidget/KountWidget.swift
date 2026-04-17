import WidgetKit
import SwiftUI
import SwiftData

// MARK: - Timeline Entry

struct KountEntry: TimelineEntry {
    let date: Date
    let events: [WidgetEvent]
    let isPro: Bool

    static let placeholder = KountEntry(date: .now, events: [
        WidgetEvent(id: UUID(), name: "Coffee", iconName: "cup.and.saucer.fill", colorHex: "#FF9500", count: 42),
        WidgetEvent(id: UUID(), name: "Workout", iconName: "figure.run", colorHex: "#34C759", count: 15),
        WidgetEvent(id: UUID(), name: "Reading", iconName: "book.fill", colorHex: "#007AFF", count: 8),
    ], isPro: true)

    static let empty = KountEntry(date: .now, events: [], isPro: false)
}

struct WidgetEvent: Identifiable {
    let id: UUID
    let name: String
    let iconName: String
    let colorHex: String
    let count: Int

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
            return KountEntry(date: .now, events: events.map {
                WidgetEvent(
                    id: $0.id,
                    name: $0.name,
                    iconName: $0.iconName,
                    colorHex: $0.colorHex,
                    count: $0.totalCount
                )
            }, isPro: isPro)
        } catch {
            return .empty
        }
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

// MARK: - Widget Configurations

struct KountSingleWidget: Widget {
    let kind = "KountSingleWidget"

    var body: some WidgetConfiguration {
        StaticConfiguration(kind: kind, provider: KountProvider()) { entry in
            KountSmallWidgetView(entry: entry)
                .containerBackground(for: .widget) {
                    Color(red: 0.05, green: 0.05, blue: 0.05)
                }
        }
        .configurationDisplayName("Single Counter")
        .description("Track one event at a glance.")
        .supportedFamilies([.systemSmall])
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
