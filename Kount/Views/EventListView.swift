import SwiftUI
import SwiftData

struct EventListView: View {
    @Environment(\.modelContext) private var modelContext
    @Environment(PurchaseManager.self) private var purchaseManager
    @State private var viewModel: EventListViewModel?
    @State private var activeSheet: ActiveSheet?
    @State private var eventToDelete: TrackedEvent?

    enum ActiveSheet: Identifiable {
        case add
        case edit(TrackedEvent)
        case detail(TrackedEvent)
        case settings
        case paywall

        var id: String {
            switch self {
            case .add: return "add"
            case .edit(let e): return "edit-\(e.id)"
            case .detail(let e): return "detail-\(e.id)"
            case .settings: return "settings"
            case .paywall: return "paywall"
            }
        }
    }

    var body: some View {
        NavigationStack {
            ZStack {
                KountColors.background.ignoresSafeArea()

                if let vm = viewModel {
                    if vm.events.isEmpty {
                        EmptyStateView { addEventTapped() }
                    } else {
                        eventList(vm: vm)
                    }
                }
            }
            .navigationTitle("Kountr")
            .navigationBarTitleDisplayMode(.large)
            .toolbarColorScheme(.dark, for: .navigationBar)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button {
                        activeSheet = .settings
                    } label: {
                        Image(systemName: "gearshape")
                            .foregroundStyle(KountColors.textSecondary)
                    }
                    .accessibilityLabel("Settings")
                    .accessibilityIdentifier("settingsButton")
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        addEventTapped()
                    } label: {
                        Image(systemName: "plus.circle.fill")
                            .font(.system(size: 22))
                            .foregroundStyle(KountColors.accentGreen)
                    }
                    .accessibilityLabel("Add event")
                    .accessibilityIdentifier("addEventButton")
                }
            }
        }
        .task {
            viewModel = EventListViewModel(modelContext: modelContext)
        }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.willEnterForegroundNotification)) { _ in
            viewModel?.loadEvents()
        }
        .onReceive(NotificationCenter.default.publisher(for: .NSPersistentStoreRemoteChange).receive(on: DispatchQueue.main)) { _ in
            viewModel?.loadEvents()
        }
        .onReceive(NotificationCenter.default.publisher(for: ModelContext.didSave).receive(on: DispatchQueue.main)) { _ in
            viewModel?.loadEvents()
        }
        .sheet(item: $activeSheet, onDismiss: { viewModel?.loadEvents() }) { sheet in
            switch sheet {
            case .add:
                AddEditEventView(modelContext: modelContext, isPro: purchaseManager.isPro)
            case .edit(let event):
                AddEditEventView(modelContext: modelContext, event: event, isPro: purchaseManager.isPro)
            case .detail(let event):
                EventDetailView(event: event, modelContext: modelContext)
            case .settings:
                SettingsView(viewModel: viewModel)
            case .paywall:
                ProPaywallView()
            }
        }
        .alert("Live Activity", isPresented: Binding(
            get: { LiveActivityManager.shared.lastError != nil },
            set: { if !$0 { LiveActivityManager.shared.lastError = nil } }
        )) {
            Button("OK") {}
        } message: {
            Text(LiveActivityManager.shared.lastError ?? "")
        }
        .alert("Delete Event", isPresented: Binding(
            get: { eventToDelete != nil },
            set: { if !$0 { eventToDelete = nil } }
        )) {
            Button("Cancel", role: .cancel) { eventToDelete = nil }
            Button("Delete", role: .destructive) {
                if let event = eventToDelete {
                    viewModel?.deleteEvent(event)
                    eventToDelete = nil
                }
            }
        } message: {
            if let event = eventToDelete {
                Text("Delete \"\(event.name)\" and all \(event.totalCount) occurrences?")
            }
        }
    }

    private func addEventTapped() {
        let eventCount = viewModel?.events.count ?? 0
        if ProGate.canCreateEvent(isPro: purchaseManager.isPro, eventCount: eventCount) {
            activeSheet = .add
        } else {
            activeSheet = .paywall
        }
    }

    private func eventList(vm: EventListViewModel) -> some View {
        List {
            ForEach(vm.events, id: \.id) { event in
                EventRow(
                    event: event,
                    isPinned: vm.pinnedEventID == event.id,
                    totalCount: vm.totalCount(for: event),
                    lastOccurrence: vm.lastOccurrence(for: event),
                    onIncrement: { vm.increment(event) },
                    onTap: { activeSheet = .detail(event) }
                )
                .listRowBackground(KountColors.cardBackground)
                .listRowSeparator(.hidden)
                .contextMenu {
                    Button {
                        Task { await vm.togglePin(event) }
                    } label: {
                        if vm.pinnedEventID == event.id {
                            Label("Unpin from Lock Screen", systemImage: "pin.slash")
                        } else {
                            Label("Pin to Lock Screen", systemImage: "pin")
                        }
                    }
                }
                .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                    Button(role: .destructive) {
                        eventToDelete = event
                    } label: {
                        Label("Delete", systemImage: "trash")
                    }
                    Button {
                        activeSheet = .edit(event)
                    } label: {
                        Label("Edit", systemImage: "pencil")
                    }
                    .tint(.orange)
                }
                .swipeActions(edge: .leading, allowsFullSwipe: true) {
                    Button {
                        vm.removeLastOccurrence(from: event)
                    } label: {
                        Label("-1", systemImage: "minus.circle")
                    }
                    .tint(KountColors.accentRed)
                }
            }
            .onMove { source, destination in
                vm.moveEvents(from: source, to: destination)
            }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
    }
}
