import ActivityKit
import SwiftUI
import WidgetKit

struct KountrLiveActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: KountrActivityAttributes.self) { context in
            lockScreenView(context: context)
                .activityBackgroundTint(Color.black)
                .activitySystemActionForegroundColor(Color(red: 0, green: 1, blue: 0.5))
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    HStack(spacing: 8) {
                        Image(systemName: context.attributes.iconName)
                            .font(.system(size: 18))
                            .foregroundStyle(tint(context))
                        Text(context.attributes.eventName)
                            .font(.system(size: 14, weight: .semibold))
                            .foregroundStyle(.white)
                            .lineLimit(1)
                    }
                }
                DynamicIslandExpandedRegion(.trailing) {
                    Text("\(context.state.count)")
                        .font(.system(size: 28, weight: .black, design: .monospaced))
                        .foregroundStyle(Color(red: 0, green: 1, blue: 0.5))
                        .contentTransition(.numericText())
                }
                DynamicIslandExpandedRegion(.bottom) {
                    HStack {
                        Spacer()
                        Button(intent: IncrementEventIntent(eventID: context.attributes.eventID.uuidString)) {
                            HStack(spacing: 6) {
                                Image(systemName: "plus.circle.fill")
                                Text("+1")
                                    .fontWeight(.bold)
                            }
                            .font(.system(size: 15))
                            .padding(.horizontal, 18)
                            .padding(.vertical, 8)
                            .background(Color(red: 0, green: 1, blue: 0.5).opacity(0.2))
                            .foregroundStyle(Color(red: 0, green: 1, blue: 0.5))
                            .clipShape(Capsule())
                        }
                        .buttonStyle(.plain)
                        Spacer()
                    }
                }
            } compactLeading: {
                Image(systemName: context.attributes.iconName)
                    .foregroundStyle(tint(context))
            } compactTrailing: {
                Text("\(context.state.count)")
                    .font(.system(.body, design: .monospaced).weight(.bold))
                    .foregroundStyle(Color(red: 0, green: 1, blue: 0.5))
                    .contentTransition(.numericText())
            } minimal: {
                Image(systemName: context.attributes.iconName)
                    .foregroundStyle(tint(context))
            }
            .keylineTint(tint(context))
        }
    }

    private func tint(_ context: ActivityViewContext<KountrActivityAttributes>) -> Color {
        Color(hex: context.attributes.colorHex) ?? Color(red: 0, green: 1, blue: 0.5)
    }

    @ViewBuilder
    private func lockScreenView(context: ActivityViewContext<KountrActivityAttributes>) -> some View {
        HStack(spacing: 14) {
            Image(systemName: context.attributes.iconName)
                .font(.system(size: 26))
                .foregroundStyle(tint(context))
                .frame(width: 48, height: 48)
                .background(tint(context).opacity(0.15))
                .clipShape(RoundedRectangle(cornerRadius: 12))

            VStack(alignment: .leading, spacing: 2) {
                Text(context.attributes.eventName)
                    .font(.system(size: 16, weight: .semibold))
                    .foregroundStyle(.white)
                    .lineLimit(1)
                Text("Tap +1 to log")
                    .font(.system(size: 12))
                    .foregroundStyle(.white.opacity(0.6))
            }

            Spacer()

            Text("\(context.state.count)")
                .font(.system(size: 34, weight: .black, design: .monospaced))
                .foregroundStyle(Color(red: 0, green: 1, blue: 0.5))
                .contentTransition(.numericText())

            Button(intent: IncrementEventIntent(eventID: context.attributes.eventID.uuidString)) {
                Image(systemName: "plus.circle.fill")
                    .font(.system(size: 34))
                    .foregroundStyle(Color(red: 0, green: 1, blue: 0.5))
            }
            .buttonStyle(.plain)
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 14)
    }
}
