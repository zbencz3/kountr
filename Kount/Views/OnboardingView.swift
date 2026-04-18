import SwiftUI

struct OnboardingView: View {
    let onContinue: () -> Void

    var body: some View {
        ZStack {
            KountColors.background.ignoresSafeArea()

            VStack(spacing: 0) {
                Spacer(minLength: 24)

                VStack(spacing: 10) {
                    Image(systemName: "number")
                        .font(.system(size: 56, weight: .black, design: .monospaced))
                        .foregroundStyle(KountColors.accentGreen)
                        .padding(.bottom, 4)

                    Text("Kountr")
                        .font(.system(size: 40, weight: .black, design: .monospaced))
                        .foregroundStyle(KountColors.textPrimary)

                    Text("Tap to count anything.")
                        .font(KountFonts.subtitle)
                        .foregroundStyle(KountColors.textSecondary)
                }

                Spacer(minLength: 24)

                VStack(alignment: .leading, spacing: 22) {
                    bullet(
                        icon: "square.grid.2x2.fill",
                        title: "Everywhere iOS lives",
                        subtitle: "Home + Lock Screen widgets, Live Activity, Dynamic Island."
                    )
                    bullet(
                        icon: "mic.fill",
                        title: "Siri and Shortcuts",
                        subtitle: "“Hey Siri, log a coffee.” Full Shortcuts library built in."
                    )
                    bullet(
                        icon: "lock.fill",
                        title: "Private by default",
                        subtitle: "Face ID lock for sensitive counters. Your data stays on your devices, synced via iCloud."
                    )
                    bullet(
                        icon: "chart.bar.fill",
                        title: "Insights when you want them",
                        subtitle: "Streaks, charts, and a year-at-a-glance contribution grid."
                    )
                }
                .padding(.horizontal, 28)

                Spacer()

                Button(action: onContinue) {
                    Text("Get Started")
                        .font(KountFonts.title)
                        .foregroundStyle(.black)
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 16)
                        .background(KountColors.accentGreen)
                        .clipShape(RoundedRectangle(cornerRadius: 14))
                }
                .padding(.horizontal, 24)
                .padding(.bottom, 24)
            }
        }
    }

    private func bullet(icon: String, title: String, subtitle: String) -> some View {
        HStack(alignment: .top, spacing: 16) {
            Image(systemName: icon)
                .font(.system(size: 20))
                .foregroundStyle(KountColors.accentGreen)
                .frame(width: 28, height: 28)

            VStack(alignment: .leading, spacing: 3) {
                Text(title)
                    .font(KountFonts.cardTitle)
                    .foregroundStyle(KountColors.textPrimary)
                Text(subtitle)
                    .font(KountFonts.caption)
                    .foregroundStyle(KountColors.textSecondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}
