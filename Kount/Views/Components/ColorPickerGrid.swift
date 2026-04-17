import SwiftUI

struct ColorPickerGrid: View {
    @Binding var selectedColorHex: String
    var colors: [String] = Constants.eventColors

    private let columns = Array(repeating: GridItem(.flexible(), spacing: 12), count: 8)

    var body: some View {
        LazyVGrid(columns: columns, spacing: 12) {
            ForEach(colors, id: \.self) { hex in
                Button {
                    selectedColorHex = hex
                } label: {
                    Circle()
                        .fill(Color(hex: hex) ?? .gray)
                        .frame(width: 32, height: 32)
                        .overlay(
                            Circle()
                                .stroke(Color.white, lineWidth: selectedColorHex == hex ? 2.5 : 0)
                        )
                        .overlay(
                            selectedColorHex == hex
                                ? Image(systemName: "checkmark")
                                    .font(.system(size: 12, weight: .bold))
                                    .foregroundStyle(.white)
                                : nil
                        )
                }
                .buttonStyle(.plain)
            }
        }
    }
}
