import CryptoKit
import Foundation

struct DeviceInfo: Codable, Identifiable {
    let udid: String
    var id: String { udid }
}

enum APIError: Error {
    case noReachableEndpoint
    case http(Int, String)
    case decode
}

actor APIClient {
    let pairing: PairingPayload
    private let session: URLSession
    private let pinDelegate: PinningDelegate
    private var resolvedBase: URL?

    init(pairing: PairingPayload) {
        self.pairing = pairing
        let cfg = URLSessionConfiguration.ephemeral
        cfg.timeoutIntervalForRequest = 4
        let delegate = PinningDelegate(fpHex: pairing.fp)
        self.pinDelegate = delegate
        self.session = URLSession(configuration: cfg, delegate: delegate, delegateQueue: nil)
    }

    func ping() async throws { _ = try await get("/v1/ping") as Empty }
    func devices() async throws -> [DeviceInfo] {
        struct R: Codable { let devices: [DeviceInfo] }
        return (try await get("/v1/devices") as R).devices
    }
    func setLocation(udid: String?, lat: Double, lon: Double) async throws {
        struct B: Codable { let udid: String?; let lat: Double; let lon: Double }
        _ = try await post("/v1/location", body: B(udid: udid, lat: lat, lon: lon)) as Empty
    }
    func clear(udid: String?) async throws {
        struct B: Codable { let udid: String? }
        _ = try await post("/v1/clear", body: B(udid: udid)) as Empty
    }

    // MARK: - endpoint racing

    /// Try every candidate URL in parallel, hold onto the first that successfully responds to /v1/ping.
    func resolveBase(extra: [URL] = []) async throws -> URL {
        if let b = resolvedBase { return b }
        let candidates = (pairing.endpoints.compactMap(URL.init(string:)) + extra).uniqued()
        if candidates.isEmpty { throw APIError.noReachableEndpoint }
        let winner = try await race(candidates)
        resolvedBase = winner
        return winner
    }

    func invalidateBase() { resolvedBase = nil }

    private func race(_ urls: [URL]) async throws -> URL {
        return try await withThrowingTaskGroup(of: URL.self) { group in
            for u in urls {
                group.addTask { [self] in
                    var req = URLRequest(url: u.appendingPathComponent("v1/ping"))
                    req.setValue("Bearer \(pairing.token)", forHTTPHeaderField: "Authorization")
                    let (_, resp) = try await session.data(for: req)
                    if let h = resp as? HTTPURLResponse, h.statusCode == 200 { return u }
                    throw APIError.http((resp as? HTTPURLResponse)?.statusCode ?? -1, "")
                }
            }
            for try await first in group {
                group.cancelAll()
                return first
            }
            throw APIError.noReachableEndpoint
        }
    }

    // MARK: - HTTP helpers

    private struct Empty: Codable {}

    private func get<R: Decodable>(_ path: String) async throws -> R {
        let base = try await resolveBase()
        var req = URLRequest(url: base.appendingPathComponent(path.trimmingCharacters(in: .init(charactersIn: "/"))))
        req.setValue("Bearer \(pairing.token)", forHTTPHeaderField: "Authorization")
        return try await send(req)
    }

    private func post<B: Encodable, R: Decodable>(_ path: String, body: B) async throws -> R {
        let base = try await resolveBase()
        var req = URLRequest(url: base.appendingPathComponent(path.trimmingCharacters(in: .init(charactersIn: "/"))))
        req.httpMethod = "POST"
        req.setValue("Bearer \(pairing.token)", forHTTPHeaderField: "Authorization")
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try JSONEncoder().encode(body)
        return try await send(req)
    }

    private func send<R: Decodable>(_ req: URLRequest) async throws -> R {
        let (data, resp) = try await session.data(for: req)
        guard let http = resp as? HTTPURLResponse else { throw APIError.http(-1, "no http") }
        guard (200..<300).contains(http.statusCode) else {
            throw APIError.http(http.statusCode, String(data: data, encoding: .utf8) ?? "")
        }
        if R.self == Empty.self {
            return Empty() as! R
        }
        do { return try JSONDecoder().decode(R.self, from: data) }
        catch { throw APIError.decode }
    }
}

// MARK: - cert pinning

private final class PinningDelegate: NSObject, URLSessionDelegate {
    let fpHex: String
    init(fpHex: String) { self.fpHex = fpHex.lowercased() }

    func urlSession(_ session: URLSession,
                    didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        guard challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
              let trust = challenge.protectionSpace.serverTrust
        else {
            return completionHandler(.cancelAuthenticationChallenge, nil)
        }
        let chain = (SecTrustCopyCertificateChain(trust) as? [SecCertificate]) ?? []
        guard let leaf = chain.first else {
            return completionHandler(.cancelAuthenticationChallenge, nil)
        }
        let der = SecCertificateCopyData(leaf) as Data
        let hash = SHA256.hash(data: der).map { String(format: "%02x", $0) }.joined()
        if hash == fpHex {
            completionHandler(.useCredential, URLCredential(trust: trust))
        } else {
            completionHandler(.cancelAuthenticationChallenge, nil)
        }
    }
}

private extension Array where Element: Hashable {
    func uniqued() -> [Element] {
        var seen = Set<Element>(); return filter { seen.insert($0).inserted }
    }
}
