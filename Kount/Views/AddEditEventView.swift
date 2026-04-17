import SwiftUI
import SwiftData
import WidgetKit

struct AddEditEventView: View {
    @Environment(\.dismiss) private var dismiss
    let modelContext: ModelContext
    let event: TrackedEvent?
    let isPro: Bool

    @State private var name: String
    @State private var subtitle: String
    @State private var details: String
    @State private var selectedIcon: String
    @State private var selectedColorHex: String
    @State private var showPaywall = false

    private var isEditing: Bool { event != nil }
    private var isValid: Bool { !name.trimmingCharacters(in: .whitespaces).isEmpty }

    private var availableIcons: [String] { isPro ? Constants.eventIcons : Constants.freeEventIcons }
    private var availableColors: [String] { isPro ? Constants.eventColors : Constants.freeEventColors }

    init(modelContext: ModelContext, event: TrackedEvent? = nil, isPro: Bool = false) {
        self.modelContext = modelContext
        self.event = event
        self.isPro = isPro
        _name = State(initialValue: event?.name ?? "")
        _subtitle = State(initialValue: event?.subtitle ?? "")
        _details = State(initialValue: event?.details ?? "")
        _selectedIcon = State(initialValue: event?.iconName ?? "star.fill")
        _selectedColorHex = State(initialValue: event?.colorHex ?? Constants.freeEventColors.randomElement()!)
    }

    var body: some View {
        NavigationStack {
            ZStack {
                KountColors.background.ignoresSafeArea()

                ScrollView {
                    VStack(spacing: 24) {
                        previewCard
                        nameSection
                        detailsSection
                        iconSection
                        colorSection
                    }
                    .padding(16)
                }
            }
            .onAppear {
                if let event {
                    name = event.name
                    subtitle = event.subtitle ?? ""
                    details = event.details ?? ""
                    selectedIcon = event.iconName
                    selectedColorHex = event.colorHex
                }
            }
            .sheet(isPresented: $showPaywall) { ProPaywallView() }
            .navigationTitle(isEditing ? "Edit Event" : "New Event")
            .navigationBarTitleDisplayMode(.inline)
            .toolbarColorScheme(.dark, for: .navigationBar)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                        .foregroundStyle(KountColors.textSecondary)
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button(isEditing ? "Save" : "Add") {
                        save()
                        dismiss()
                    }
                    .foregroundStyle(KountColors.accentGreen)
                    .disabled(!isValid)
                }
            }
        }
    }

    // MARK: - Preview

    private var previewCard: some View {
        HStack(spacing: 12) {
            Image(systemName: selectedIcon)
                .font(.system(size: 20))
                .foregroundStyle(selectedColor)
                .frame(width: 40, height: 40)
                .background(selectedColor.opacity(0.15))
                .clipShape(RoundedRectangle(cornerRadius: 10))

            VStack(alignment: .leading, spacing: 2) {
                Text(name.isEmpty ? "Event Name" : name)
                    .font(KountFonts.cardTitle)
                    .foregroundStyle(name.isEmpty ? KountColors.textTertiary : KountColors.textPrimary)

                if !subtitle.isEmpty {
                    Text(subtitle)
                        .font(KountFonts.caption)
                        .foregroundStyle(KountColors.textSecondary)
                }
            }

            Spacer()

            Text("0")
                .font(KountFonts.countMedium)
                .foregroundStyle(KountColors.accentGreen)
        }
        .padding(16)
        .background(KountColors.cardBackground)
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(
            RoundedRectangle(cornerRadius: 12)
                .stroke(KountColors.cardBorder, lineWidth: 0.5)
        )
    }

    // MARK: - Name

    private var nameSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("NAME")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)

            TextField("Event name", text: $name)
                .font(KountFonts.body)
                .foregroundStyle(KountColors.textPrimary)
                .padding(12)
                .background(KountColors.cardBackground)
                .clipShape(RoundedRectangle(cornerRadius: 10))
                .overlay(
                    RoundedRectangle(cornerRadius: 10)
                        .stroke(KountColors.cardBorder, lineWidth: 0.5)
                )

            TextField("Subtitle (optional)", text: $subtitle)
                .font(KountFonts.body)
                .foregroundStyle(KountColors.textPrimary)
                .padding(12)
                .background(KountColors.cardBackground)
                .clipShape(RoundedRectangle(cornerRadius: 10))
                .overlay(
                    RoundedRectangle(cornerRadius: 10)
                        .stroke(KountColors.cardBorder, lineWidth: 0.5)
                )
        }
    }

    // MARK: - Details

    private var detailsSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text("DETAILS")
                    .font(KountFonts.metadata)
                    .foregroundStyle(KountColors.textSecondary)
                if !isPro { ProBadge() }
                Spacer()
            }

            ZStack(alignment: .topLeading) {
                TextEditor(text: $details)
                    .font(KountFonts.body)
                    .foregroundStyle(KountColors.textPrimary)
                    .scrollContentBackground(.hidden)
                    .padding(8)
                    .frame(minHeight: 100)
                    .background(KountColors.cardBackground)
                    .clipShape(RoundedRectangle(cornerRadius: 10))
                    .overlay(
                        RoundedRectangle(cornerRadius: 10)
                            .stroke(KountColors.cardBorder, lineWidth: 0.5)
                    )
                    .disabled(!isPro)

                if details.isEmpty {
                    Text(isPro ? "Notes, context, description — shown in the event's detail screen." : "Unlock with Pro to add rich notes to your events.")
                        .font(KountFonts.body)
                        .foregroundStyle(KountColors.textTertiary)
                        .padding(12)
                        .allowsHitTesting(false)
                }

                if !isPro {
                    Color.black.opacity(0.0001)
                        .onTapGesture { showPaywall = true }
                }
            }
        }
    }

    // MARK: - Icon

    private var iconSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("ICON")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)

            IconPicker(selectedIcon: $selectedIcon, accentColor: selectedColor, icons: availableIcons)
                .padding(12)
                .background(KountColors.cardBackground)
                .clipShape(RoundedRectangle(cornerRadius: 12))
                .overlay(
                    RoundedRectangle(cornerRadius: 12)
                        .stroke(KountColors.cardBorder, lineWidth: 0.5)
                )
        }
    }

    // MARK: - Color

    private var colorSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("COLOR")
                .font(KountFonts.metadata)
                .foregroundStyle(KountColors.textSecondary)

            ColorPickerGrid(selectedColorHex: $selectedColorHex, colors: availableColors)
                .padding(12)
                .background(KountColors.cardBackground)
                .clipShape(RoundedRectangle(cornerRadius: 12))
                .overlay(
                    RoundedRectangle(cornerRadius: 12)
                        .stroke(KountColors.cardBorder, lineWidth: 0.5)
                )
        }
    }

    // MARK: - Helpers

    private var selectedColor: Color {
        Color(hex: selectedColorHex) ?? .green
    }

    private func save() {
        let store = EventStore(modelContext: modelContext)
        let trimmedName = name.trimmingCharacters(in: .whitespaces)
        let trimmedSubtitle = subtitle.trimmingCharacters(in: .whitespaces)
        let trimmedDetails = details.trimmingCharacters(in: .whitespacesAndNewlines)
        let detailsValue: String? = isPro && !trimmedDetails.isEmpty ? trimmedDetails : (isPro ? nil : event?.details)

        if let event {
            store.updateEvent(
                event,
                name: trimmedName,
                subtitle: trimmedSubtitle.isEmpty ? nil : trimmedSubtitle,
                details: detailsValue,
                iconName: selectedIcon,
                colorHex: selectedColorHex
            )
        } else {
            store.createEvent(
                name: trimmedName,
                subtitle: trimmedSubtitle.isEmpty ? nil : trimmedSubtitle,
                details: detailsValue,
                iconName: selectedIcon,
                colorHex: selectedColorHex
            )
        }
        WidgetCenter.shared.reloadAllTimelines()
    }
}
