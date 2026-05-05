import Foundation
import Security

// MARK: - Payload

struct PairingPayload: Codable, Equatable {
    let v: Int
    let endpoints: [String]
    let token: String
    let fp: String              // cert SHA-256 hex (no colons)
}

enum PairingURL {
    /// Parses `virtualgps://pair?d=<base64url-json>`
    static func parse(_ url: URL) -> PairingPayload? {
        guard url.scheme == "virtualgps", url.host == "pair" else { return nil }
        guard let comps = URLComponents(url: url, resolvingAgainstBaseURL: false),
              let d = comps.queryItems?.first(where: { $0.name == "d" })?.value
        else { return nil }
        guard let data = Data(base64URLEncoded: d) else { return nil }
        return try? JSONDecoder().decode(PairingPayload.self, from: data)
    }
}

private extension Data {
    init?(base64URLEncoded s: String) {
        var t = s.replacingOccurrences(of: "-", with: "+")
                  .replacingOccurrences(of: "_", with: "/")
        let pad = (4 - t.count % 4) % 4
        t.append(String(repeating: "=", count: pad))
        guard let d = Data(base64Encoded: t) else { return nil }
        self = d
    }
}

// MARK: - Keychain store

enum PairingStore {
    private static let service = "VirtualGPS"
    private static let account = "pairing.v1"

    static func save(_ p: PairingPayload) throws {
        let data = try JSONEncoder().encode(p)
        let q: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
        ]
        SecItemDelete(q as CFDictionary)
        var add = q
        add[kSecValueData as String] = data
        let status = SecItemAdd(add as CFDictionary, nil)
        guard status == errSecSuccess else { throw NSError(domain: NSOSStatusErrorDomain, code: Int(status)) }
    }

    static func load() -> PairingPayload? {
        let q: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne,
        ]
        var item: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &item) == errSecSuccess,
              let data = item as? Data
        else { return nil }
        return try? JSONDecoder().decode(PairingPayload.self, from: data)
    }

    static func clear() throws {
        let q: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
        ]
        SecItemDelete(q as CFDictionary)
    }
}
