import SwiftUI

@main
struct VirtualGPSApp: App {
    @StateObject private var session = AppSession()

    var body: some Scene {
        WindowGroup {
            RootView().environmentObject(session)
        }
    }
}

@MainActor
final class AppSession: ObservableObject {
    @Published var pairing: PairingPayload? = PairingStore.load()

    func setPairing(_ p: PairingPayload) {
        try? PairingStore.save(p)
        pairing = p
    }

    func clearPairing() {
        try? PairingStore.clear()
        pairing = nil
    }
}

struct RootView: View {
    @EnvironmentObject var session: AppSession
    var body: some View {
        if session.pairing == nil {
            PairingView()
        } else {
            MainView()
        }
    }
}
