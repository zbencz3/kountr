import SwiftUI

struct CounterButton: View {
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Image(systemName: "plus")
                .font(.system(size: 16, weight: .bold))
                .foregroundStyle(.black)
                .frame(width: 36, height: 36)
                .background(KountColors.accentGreen)
                .clipShape(Circle())
        }
        .buttonStyle(.plain)
    }
}
