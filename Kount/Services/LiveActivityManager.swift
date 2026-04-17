import ActivityKit
import Foundation

@MainActor
final class LiveActivityManager {
    static let shared = LiveActivityManager()

    private init() {}

    var isEnabled: Bool {
        ActivityAuthorizationInfo().areActivitiesEnabled
    }

    var pinnedEventID: UUID? {
        PinnedEventStore.load()
    }

    func pin(event: TrackedEvent) {
        guard isEnabled else { return }

        endAllActivities()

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
        } catch {
            PinnedEventStore.save(nil)
        }
    }

    func unpin() {
        endAllActivities()
        PinnedEventStore.save(nil)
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

    private func endAllActivities() {
        Task {
            for activity in Activity<KountrActivityAttributes>.activities {
                await activity.end(nil, dismissalPolicy: .immediate)
            }
        }
    }
}
