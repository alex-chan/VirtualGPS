import Foundation

/// Bonjour browser for `_virtualgps._tcp` that publishes resolved
/// `https://<host>:<port>` URLs as it sees them.
@MainActor
final class MDNSBrowser: NSObject, ObservableObject, NetServiceBrowserDelegate, NetServiceDelegate {
    @Published private(set) var endpoints: [URL] = []
    private let browser = NetServiceBrowser()
    private var pending = Set<NetService>()

    func start() {
        browser.delegate = self
        browser.searchForServices(ofType: "_virtualgps._tcp.", inDomain: "local.")
    }

    func stop() {
        browser.stop()
        pending.forEach { $0.stop() }
        pending.removeAll()
    }

    func netServiceBrowser(_ browser: NetServiceBrowser,
                           didFind service: NetService,
                           moreComing: Bool) {
        service.delegate = self
        pending.insert(service)
        service.resolve(withTimeout: 3.0)
    }

    func netServiceBrowser(_ browser: NetServiceBrowser,
                           didRemove service: NetService,
                           moreComing: Bool) {
        pending.remove(service)
    }

    func netServiceDidResolveAddress(_ sender: NetService) {
        defer { pending.remove(sender) }
        guard let host = sender.hostName, sender.port > 0 else { return }
        // hostName ends with "." — strip
        let h = host.hasSuffix(".") ? String(host.dropLast()) : host
        guard let url = URL(string: "https://\(h):\(sender.port)") else { return }
        if !endpoints.contains(url) {
            endpoints.append(url)
        }
    }

    func netService(_ sender: NetService, didNotResolve errorDict: [String: NSNumber]) {
        pending.remove(sender)
    }
}
