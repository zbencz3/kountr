import SwiftUI

struct EventRow: View {
    let event: TrackedEvent
    let isPinned: Bool
    let totalCount: Int
    let lastOccurrence: Date?
    let onIncrement: () -> Void
    let onTap: () -> Void

    init(
        event: TrackedEvent,
        isPinned: Bool = false,
        totalCount: Int? = nil,
        lastOccurrence: Date? = nil,
        onIncrement: @escaping () -> Void,
        onTap: @escaping () -> Void
    ) {
        self.event = event
        self.isPinned = isPinned
        self.totalCount = totalCount ?? event.totalCount
        self.lastOccurrence = lastOccurrence ?? event.lastOccurrence
        self.onIncrement = onIncrement
        self.onTap = onTap
    }

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: event.iconName)
                .font(.system(size: 20))
                .foregroundStyle(event.color)
                .frame(width: 40, height: 40)
                .background(event.color.opacity(0.15))
                .clipShape(RoundedRectangle(cornerRadius: 10))

            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 6) {
                    Text(event.name)
                        .font(KountFonts.cardTitle)
                        .foregroundStyle(KountColors.textPrimary)
                    if isPinned {
                        Image(systemName: "pin.fill")
                            .font(.system(size: 10))
                            .foregroundStyle(KountColors.accentYellow)
                    }
                }

                if let subtitle = event.subtitle, !subtitle.isEmpty {
                    Text(subtitle)
                        .font(KountFonts.caption)
                        .foregroundStyle(KountColors.textSecondary)
                }

                if let last = lastOccurrence {
                    Text(last.relativeString)
                        .font(KountFonts.metadata)
                        .foregroundStyle(KountColors.textTertiary)
                }
            }

            Spacer()

            Text("\(totalCount)")
                .font(KountFonts.countMedium)
                .foregroundStyle(KountColors.accentGreen)
                .contentTransition(.numericText())

            CounterButton(action: onIncrement)
        }
        .padding(.vertical, 4)
        .contentShape(Rectangle())
        .onTapGesture { onTap() }
    }
}
