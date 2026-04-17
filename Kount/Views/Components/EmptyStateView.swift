import SwiftUI

struct EmptyStateView: View {
    let onAddEvent: () -> Void

    var body: some View {
        VStack(spacing: 24) {
            Image(systemName: "plus.circle.dashed")
                .font(.system(size: 64))
                .foregroundStyle(KountColors.textTertiary)

            VStack(spacing: 8) {
                Text("No Events Yet")
                    .font(KountFonts.titleLarge)
                    .foregroundStyle(KountColors.textPrimary)

                Text("Create your first event to start tracking")
                    .font(KountFonts.caption)
                    .foregroundStyle(KountColors.textSecondary)
                    .multilineTextAlignment(.center)
            }

            Button(action: onAddEvent) {
                HStack(spacing: 8) {
                    Image(systemName: "plus")
                        .font(.system(size: 14, weight: .bold))
                    Text("Add Event")
                        .font(KountFonts.label)
                }
                .foregroundStyle(.black)
                .padding(.horizontal, 24)
                .padding(.vertical, 12)
                .background(KountColors.accentGreen)
                .clipShape(Capsule())
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
