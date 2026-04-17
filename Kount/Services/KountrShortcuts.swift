import AppIntents

struct KountrShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(
            intent: IncrementEventIntent(),
            phrases: [
                "Log \(\.$event) in \(.applicationName)",
                "Add one \(\.$event) in \(.applicationName)",
                "Increment \(\.$event) in \(.applicationName)",
            ],
            shortTitle: "Log Event",
            systemImageName: "plus.circle.fill"
        )
        AppShortcut(
            intent: DecrementEventIntent(),
            phrases: [
                "Remove last \(\.$event) from \(.applicationName)",
                "Undo \(\.$event) in \(.applicationName)",
            ],
            shortTitle: "Undo Event",
            systemImageName: "minus.circle.fill"
        )
        AppShortcut(
            intent: GetCountIntent(),
            phrases: [
                "How many \(\.$event) in \(.applicationName)",
                "\(\.$event) count in \(.applicationName)",
            ],
            shortTitle: "Get Count",
            systemImageName: "number"
        )
        AppShortcut(
            intent: GetStatsIntent(),
            phrases: [
                "\(\.$event) stats in \(.applicationName)",
                "Show \(\.$event) stats in \(.applicationName)",
            ],
            shortTitle: "Get Stats",
            systemImageName: "chart.bar.fill"
        )
        AppShortcut(
            intent: CreateEventIntent(),
            phrases: [
                "Add event to \(.applicationName)",
                "Track new event in \(.applicationName)",
            ],
            shortTitle: "New Event",
            systemImageName: "plus.app"
        )
    }
}
