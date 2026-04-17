import SwiftUI
import SwiftData

struct EventListView: View {
    @Environment(\.modelContext) private var modelContext
    @Environment(PurchaseManager.self) private var purchaseManager
    @State private var viewModel: EventListViewModel?
    @State private var showAddEvent = false
    @State private var showSettings = false
    @State private var showPaywall = false
    @State private var selectedEvent: TrackedEvent?
    @State private var editingEvent: TrackedEvent?
    @State private var eventToDelete: TrackedEvent?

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
                        showSettings = true
                    } label: {
                        Image(systemName: "gearshape")
                            .foregroundStyle(KountColors.textSecondary)
                    }
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        addEventTapped()
                    } label: {
                        Image(systemName: "plus.circle.fill")
                            .font(.system(size: 22))
                            .foregroundStyle(KountColors.accentGreen)
                    }
                }
            }
        }
        .task {
            viewModel = EventListViewModel(modelContext: modelContext)
        }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.willEnterForegroundNotification)) { _ in
            viewModel?.loadEvents()
        }
        .sheet(isPresented: $showAddEvent) {
            viewModel?.loadEvents()
        } content: {
            AddEditEventView(modelContext: modelContext, isPro: purchaseManager.isPro)
        }
        .sheet(item: $editingEvent, onDismiss: {
            viewModel?.loadEvents()
        }) { event in
            AddEditEventView(modelContext: modelContext, event: event, isPro: purchaseManager.isPro)
        }
        .sheet(item: $selectedEvent, onDismiss: {
            viewModel?.loadEvents()
        }) { event in
            EventDetailView(event: event, modelContext: modelContext)
        }
        .sheet(isPresented: $showSettings) {
            SettingsView(viewModel: viewModel)
        }
        .sheet(isPresented: $showPaywall) {
            ProPaywallView()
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
        if !purchaseManager.isPro && eventCount >= Constants.freeEventLimit {
            showPaywall = true
        } else {
            showAddEvent = true
        }
    }

    private func eventList(vm: EventListViewModel) -> some View {
        List {
            ForEach(vm.events, id: \.id) { event in
                EventRow(
                    event: event,
                    isPinned: vm.pinnedEventID == event.id,
                    onIncrement: { vm.increment(event) },
                    onTap: { selectedEvent = event }
                )
                .listRowBackground(KountColors.cardBackground)
                .listRowSeparator(.hidden)
                .contextMenu {
                    Button {
                        vm.togglePin(event)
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
                        editingEvent = event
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
