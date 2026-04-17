import ActivityKit
import Foundation

@MainActor
@Observable
final class LiveActivityManager {
    static let shared = LiveActivityManager()

    var lastError: String?

    private init() {}

    var isEnabled: Bool {
        ActivityAuthorizationInfo().areActivitiesEnabled
    }

    var pinnedEventID: UUID? {
        PinnedEventStore.load()
    }

    func pin(event: TrackedEvent) async {
        guard isEnabled else {
            lastError = "Live Activities are disabled for Kountr. Enable in Settings > Kountr > Live Activities."
            return
        }

        await endAllActivities()

        let attributes = KountrActivityAttributes(
            eventID: event.id,
            eventName: event.name,
            iconName: event.iconName,
            colorHex: event.colorHex
        )
        let state = KountrActivityAttributes.ContentState(
            count: event.totalCount,
            lastIncrementedAt: event.lastOccurrence ?? Date()
        )

        do {
            _ = try Activity.request(
                attributes: attributes,
                content: .init(state: state, staleDate: nil),
                pushType: nil
            )
            PinnedEventStore.save(event.id)
            lastError = nil
        } catch {
            PinnedEventStore.save(nil)
            lastError = "Failed to start Live Activity: \(error.localizedDescription)"
        }
    }

    func unpin() async {
        await endAllActivities()
        PinnedEventStore.save(nil)
        lastError = nil
    }

    func update(for event: TrackedEvent) {
        guard pinnedEventID == event.id else { return }
        let state = KountrActivityAttributes.ContentState(
            count: event.totalCount,
            lastIncrementedAt: event.lastOccurrence ?? Date()
        )
        Task {
            for activity in Activity<KountrActivityAttributes>.activities
            where activity.attributes.eventID == event.id {
                await activity.update(.init(state: state, staleDate: nil))
            }
        }
    }

    private func endAllActivities() async {
        for activity in Activity<KountrActivityAttributes>.activities {
            await activity.end(nil, dismissalPolicy: .immediate)
        }
    }
}
