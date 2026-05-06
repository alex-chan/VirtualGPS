import CoreLocation
import MapKit
import SwiftUI

@MainActor
final class MainVM: ObservableObject {
    @Published var devices: [DeviceInfo] = []
    @Published var selectedUDID: String?
    @Published var pin: CLLocationCoordinate2D?
    @Published var status: String = "—"
    @Published var busy: Bool = false

    let api: APIClient
    let mdns = MDNSBrowser()

    init(pairing: PairingPayload) {
        self.api = APIClient(pairing: pairing)
    }

    func start() async {
        mdns.start()
        await refresh()
    }

    func stop() {
        mdns.stop()
    }

    func refresh() async {
        busy = true; defer { busy = false }
        do {
            // pick up any newly discovered endpoints
            let extra = mdns.endpoints
            await api.invalidateBase()
            _ = try await api.resolveBase(extra: extra)
            let ds = try await api.devices()
            self.devices = ds
            if selectedUDID == nil { selectedUDID = ds.first?.udid }
            status = "online · \(ds.count) device\(ds.count == 1 ? "" : "s")"
        } catch {
            status = "offline · \(error)"
        }
    }

    func send() async {
        guard let p = pin else { return }
        busy = true; defer { busy = false }
        do {
            try await api.setLocation(udid: selectedUDID, lat: p.latitude, lon: p.longitude)
            status = "set \(fmt(p.latitude)), \(fmt(p.longitude))"
        } catch {
            status = "send failed · \(error)"
        }
    }

    func clear() async {
        busy = true; defer { busy = false }
        do {
            try await api.clear(udid: selectedUDID)
            status = "cleared"
        } catch {
            status = "clear failed · \(error)"
        }
    }

    private func fmt(_ d: Double) -> String { String(format: "%.5f", d) }
}

struct MainView: View {
    @EnvironmentObject var session: AppSession
    @StateObject private var vm: MainVM
    @State private var camera: MapCameraPosition = .automatic
    @State private var showSettings = false

    init() {
        // Create VM lazily once we have pairing in env. Since EnvironmentObject
        // isn't accessible from init, we read directly from the keychain — same
        // source of truth.
        let p = PairingStore.load()!
        _vm = StateObject(wrappedValue: MainVM(pairing: p))
    }

    var body: some View {
        NavigationStack {
            ZStack(alignment: .bottom) {
                MapReader { proxy in
                    Map(position: $camera) {
                        if let p = vm.pin {
                            Marker("", coordinate: p)
                        }
                    }
                    .mapStyle(.standard)
                    .gesture(
                        LongPressGesture(minimumDuration: 0.4)
                            .sequenced(before: DragGesture(minimumDistance: 0, coordinateSpace: .local))
                            .onEnded { value in
                                switch value {
                                case .second(true, let drag?):
                                    if let coord = proxy.convert(drag.location, from: .local) {
                                        vm.pin = coord
                                    }
                                default:
                                    break
                                }
                            }
                    )
                }

                VStack(spacing: 12) {
                    HStack {
                        Picker("Device", selection: $vm.selectedUDID) {
                            if vm.devices.isEmpty {
                                Text("no devices").tag(String?.none)
                            }
                            ForEach(vm.devices) { d in
                                Text(short(d.udid)).tag(Optional(d.udid))
                            }
                        }
                        .pickerStyle(.menu)
                        .frame(maxWidth: .infinity, alignment: .leading)

                        Button { Task { await vm.refresh() } } label: {
                            Image(systemName: "arrow.clockwise")
                        }
                    }

                    Text(vm.status).font(.footnote).foregroundStyle(.secondary)
                        .frame(maxWidth: .infinity, alignment: .leading)

                    HStack(spacing: 12) {
                        Button {
                            Task { await vm.send() }
                        } label: {
                            Label("Send", systemImage: "paperplane.fill")
                                .labelStyle(.iconOnly)
                                .frame(maxWidth: .infinity)
                        }
                        .buttonStyle(.borderedProminent)
                        .disabled(vm.pin == nil || vm.busy)

                        Button(role: .destructive) {
                            Task { await vm.clear() }
                        } label: {
                            Label("Clear", systemImage: "xmark")
                                .labelStyle(.iconOnly)
                                .frame(maxWidth: .infinity)
                        }
                        .buttonStyle(.bordered)
                        .disabled(vm.busy)
                    }
                }
                .padding()
                .background(.thinMaterial, in: .rect(cornerRadius: 16))
                .padding()
            }
            .navigationTitle("VirtualGPS")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button { showSettings = true } label: { Image(systemName: "gear") }
                }
            }
            .sheet(isPresented: $showSettings) {
                SettingsView()
            }
            .task { await vm.start() }
            .onDisappear { vm.stop() }
        }
    }

    private func short(_ s: String) -> String {
        s.count <= 12 ? s : "\(s.prefix(8))…\(s.suffix(4))"
    }
}

struct SettingsView: View {
    @EnvironmentObject var session: AppSession
    @Environment(\.dismiss) var dismiss
    var body: some View {
        NavigationStack {
            List {
                if let p = session.pairing {
                    Section("Pairing") {
                        ForEach(p.endpoints, id: \.self) { Text($0).font(.footnote) }
                        LabeledContent("Token", value: p.token.prefix(12) + "…")
                        LabeledContent("Cert SHA-256", value: p.fp.prefix(16) + "…")
                    }
                }
                Section {
                    Button("Unpair", role: .destructive) {
                        session.clearPairing()
                        dismiss()
                    }
                }
            }
            .navigationTitle("Settings")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("Done") { dismiss() }
                }
            }
        }
    }
}
