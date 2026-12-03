// SPDX-License-Identifier: AGPL-3.0-or-later
import Foundation
import Homepixcore
import UIKit

/// One core per process (Tailscale, the page's way in, sending), its state in Application Support/core.
enum CoreHolder {
    private static let lock = NSLock()
    private static var core: HomepixcoreCore?

    static func get() throws -> HomepixcoreCore {
        lock.lock()
        defer { lock.unlock() }
        if let core { return core }
        let dir = try FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
            .appendingPathComponent("core", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        var unbacked = dir // (its Tailscale key and pairing token are this iPhone's own: never restored onto another)
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try? unbacked.setResourceValues(values)
        guard let made = HomepixcoreNew(dir.path, phoneName()) else { throw CocoaError(.featureUnsupported) }
        try made.start()
        core = made
        return made
    }
}

/// iOS only says "iPhone": the model's name from its identifier ("iPhone16,1" → "iPhone 15 Pro"), else "iPhone".
func phoneName(identifier: String = machine()) -> String { models[identifier] ?? "iPhone" }

func machine() -> String {
    var info = utsname()
    uname(&info)
    return withUnsafeBytes(of: &info.machine) { raw in String(decoding: raw.prefix { $0 != 0 }, as: UTF8.self) }
}

private let models: [String: String] = [
    "iPhone13,1": "iPhone 12 mini", "iPhone13,2": "iPhone 12", "iPhone13,3": "iPhone 12 Pro", "iPhone13,4": "iPhone 12 Pro Max",
    "iPhone14,4": "iPhone 13 mini", "iPhone14,5": "iPhone 13", "iPhone14,2": "iPhone 13 Pro", "iPhone14,3": "iPhone 13 Pro Max",
    "iPhone14,6": "iPhone SE", "iPhone14,7": "iPhone 14", "iPhone14,8": "iPhone 14 Plus", "iPhone15,2": "iPhone 14 Pro",
    "iPhone15,3": "iPhone 14 Pro Max", "iPhone15,4": "iPhone 15", "iPhone15,5": "iPhone 15 Plus", "iPhone16,1": "iPhone 15 Pro",
    "iPhone16,2": "iPhone 15 Pro Max", "iPhone17,3": "iPhone 16", "iPhone17,4": "iPhone 16 Plus", "iPhone17,1": "iPhone 16 Pro",
    "iPhone17,2": "iPhone 16 Pro Max", "iPhone17,5": "iPhone 16e",
]

/// The core's calls that give back text or an error (gomobile's `(string, error)`) come to Swift with an error
/// pointer, not as throwing: this makes them throw.
func throwing(_ call: (NSErrorPointer) -> String) throws -> String {
    var error: NSError?
    let value = call(&error)
    if let error { throw error }
    return value
}

extension HomepixcoreCore {
    /// The page's address (http://127.0.0.1:<port>/<secret>/).
    func pageAddressNow() throws -> String { try throwing { pageAddress($0) } }
}
