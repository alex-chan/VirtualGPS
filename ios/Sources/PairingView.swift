import SwiftUI

struct PairingView: View {
    @EnvironmentObject var session: AppSession
    @State private var error: String?
    @State private var manualURL: String = ""

    var body: some View {
        NavigationStack {
            ZStack {
                QRScannerView { code in
                    handle(code)
                }
                .ignoresSafeArea()

                VStack {
                    Spacer()
                    VStack(spacing: 12) {
                        Text("Point camera at the QR shown by `virtualgps pair`")
                            .font(.subheadline).foregroundStyle(.white)
                            .padding(8).background(.black.opacity(0.6)).cornerRadius(8)
                        if let error {
                            Text(error).font(.footnote).foregroundStyle(.red)
                                .padding(8).background(.black.opacity(0.6)).cornerRadius(8)
                        }
                        DisclosureGroup("Paste link instead") {
                            HStack {
                                TextField("virtualgps://pair?d=...", text: $manualURL)
                                    .textInputAutocapitalization(.never)
                                    .autocorrectionDisabled()
                                    .textFieldStyle(.roundedBorder)
                                Button("Pair") { handle(manualURL) }
                                    .buttonStyle(.borderedProminent)
                                    .disabled(manualURL.isEmpty)
                            }
                        }
                        .tint(.white).foregroundStyle(.white)
                        .padding(8).background(.black.opacity(0.6)).cornerRadius(8)
                    }
                    .padding()
                }
            }
            .navigationTitle("Pair")
            .navigationBarTitleDisplayMode(.inline)
        }
    }

    private func handle(_ code: String) {
        guard let url = URL(string: code), let payload = PairingURL.parse(url) else {
            error = "Not a VirtualGPS pairing code."
            return
        }
        session.setPairing(payload)
    }
}
