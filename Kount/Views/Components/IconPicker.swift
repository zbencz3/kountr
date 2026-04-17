import SwiftUI

struct IconPicker: View {
    @Binding var selectedIcon: String
    let accentColor: Color
    var icons: [String] = Constants.eventIcons

    private let columns = Array(repeating: GridItem(.flexible(), spacing: 12), count: 6)

    var body: some View {
        LazyVGrid(columns: columns, spacing: 12) {
            ForEach(icons, id: \.self) { icon in
                Button {
                    selectedIcon = icon
                } label: {
                    Image(systemName: icon)
                        .font(.system(size: 20))
                        .foregroundStyle(selectedIcon == icon ? .black : KountColors.textSecondary)
                        .frame(width: 44, height: 44)
                        .background(selectedIcon == icon ? accentColor : KountColors.cardBackground)
                        .clipShape(RoundedRectangle(cornerRadius: 10))
                        .overlay(
                            RoundedRectangle(cornerRadius: 10)
                                .stroke(selectedIcon == icon ? accentColor : KountColors.cardBorder, lineWidth: 1)
                        )
                }
                .buttonStyle(.plain)
            }
        }
    }
}
