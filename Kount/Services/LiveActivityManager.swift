import ActivityKit
import Foundation
import SwiftData

@MainActor
@Observable
final class LiveActivityManager {
    static let shared = LiveActivityManager()

    var lastError: String?

    private init() {}

    var isEnabled: Bool {
        ActivityAuthorizationInfo().areActivitiesEnabled
    }

    func pin(event: TrackedEvent, in context: ModelContext) async {
        guard isEnabled else {
            lastError = "Live Activities are disabled for Kountr. Enable in Settings > Kountr > Live Activities."
            return
        }

        await endAllActivities()
        unsetOtherPins(except: event, in: context)
        event.isPinned = true
        try? context.save()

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
            lastError = nil
        } catch {
            event.isPinned = false
            try? context.save()
            lastError = "Failed to start Live Activity: \(error.localizedDescription)"
        }
    }

    func unpin(event: TrackedEvent, in context: ModelContext) async {
        await endAllActivities()
        event.isPinned = false
        try? context.save()
        lastError = nil
    }

    func update(for event: TrackedEvent) {
        guard event.isPinned else { return }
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

    private func unsetOtherPins(except pinned: TrackedEvent, in context: ModelContext) {
        let descriptor = FetchDescriptor<TrackedEvent>(predicate: #Predicate { $0.isPinned == true })
        let others = (try? context.fetch(descriptor)) ?? []
        for e in others where e.id != pinned.id {
            e.isPinned = false
        }
    }

    private func endAllActivities() async {
        for activity in Activity<KountrActivityAttributes>.activities {
            await activity.end(nil, dismissalPolicy: .immediate)
        }
    }
}
