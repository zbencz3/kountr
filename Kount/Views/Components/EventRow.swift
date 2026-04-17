import SwiftUI

struct EventRow: View {
    let event: TrackedEvent
    let onIncrement: () -> Void
    let onTap: () -> Void

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: event.iconName)
                .font(.system(size: 20))
                .foregroundStyle(event.color)
                .frame(width: 40, height: 40)
                .background(event.color.opacity(0.15))
                .clipShape(RoundedRectangle(cornerRadius: 10))

            VStack(alignment: .leading, spacing: 2) {
                Text(event.name)
                    .font(KountFonts.cardTitle)
                    .foregroundStyle(KountColors.textPrimary)

                if let subtitle = event.subtitle, !subtitle.isEmpty {
                    Text(subtitle)
                        .font(KountFonts.caption)
                        .foregroundStyle(KountColors.textSecondary)
                }

                if let last = event.lastOccurrence {
                    Text(last.relativeString)
                        .font(KountFonts.metadata)
                        .foregroundStyle(KountColors.textTertiary)
                }
            }

            Spacer()

            Text("\(event.totalCount)")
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
