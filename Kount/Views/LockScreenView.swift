import SwiftUI

struct LockScreenView: View {
    @Environment(BiometricsManager.self) private var biometrics

    var body: some View {
        ZStack {
            KountColors.background.ignoresSafeArea()
            VStack(spacing: 20) {
                Image(systemName: iconName)
                    .font(.system(size: 64))
                    .foregroundStyle(KountColors.accentGreen)

                Text("Kountr is locked")
                    .font(KountFonts.titleLarge)
                    .foregroundStyle(KountColors.textPrimary)

                Text("Use \(biometrics.biometricType) to unlock")
                    .font(KountFonts.caption)
                    .foregroundStyle(KountColors.textSecondary)

                Button {
                    Task { await biometrics.authenticate() }
                } label: {
                    HStack(spacing: 8) {
                        Image(systemName: iconName)
                        Text("Unlock")
                            .font(KountFonts.title)
                    }
                    .foregroundStyle(.black)
                    .padding(.horizontal, 28)
                    .padding(.vertical, 14)
                    .background(KountColors.accentGreen)
                    .clipShape(Capsule())
                }
                .padding(.top, 12)
            }
        }
        .task {
            await biometrics.authenticate()
        }
    }

    private var iconName: String {
        switch biometrics.biometricType {
        case "Face ID": return "faceid"
        case "Touch ID": return "touchid"
        case "Optic ID": return "opticid"
        default: return "lock.fill"
        }
    }
}
