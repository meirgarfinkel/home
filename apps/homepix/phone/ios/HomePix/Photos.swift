// SPDX-License-Identifier: AGPL-3.0-or-later
// The iPhone's photos and videos for sending: the whole photo library (or, with limited access, the chosen ones),
// each original read from a copy in tmp/. Photos kept only in iCloud are skipped, never downloaded. Only read.
import Foundation
import Homepixcore
import Photos

/// Where a photo goes in the phone's import: "<year>/<original file name>".
func placeOf(created: Date?, name: String, calendar: Calendar = .current) -> String {
    let year = created.map { calendar.component(.year, from: $0) }.map(String.init) ?? "Undated"
    return "\(year)/\(name)"
}

/// The time sent with a photo: when it was taken. (Not the asset's modification date, which Photos changes for a
/// favourite, an album or its own analysis: each change would mean reading the whole original again.)
func sendTime(created: Date?) -> Int64 { Int64((created ?? Date(timeIntervalSince1970: 0)).timeIntervalSince1970) }

struct Local: Equatable {
    let key: String // the asset's local identifier
    let path: String
    let size: Int64
    let time: Int64
}

func listJson(_ files: [Local]) -> String {
    let list = files.map { ["key": $0.key, "path": $0.path, "size": $0.size, "time": $0.time] as [String: Any] }
    let data = (try? JSONSerialization.data(withJSONObject: list)) ?? Data("[]".utf8)
    return String(decoding: data, as: UTF8.self)
}

private func original(of asset: PHAsset) -> PHAssetResource? {
    let resources = PHAssetResource.assetResources(for: asset)
    let wanted: [PHAssetResourceType] = asset.mediaType == .video ? [.video] : [.photo]
    return resources.first { wanted.contains($0.type) } ?? resources.first
}

/// Every photo and video the app may read, with its original's name and size.
func libraryFiles() -> [Local] {
    var out: [Local] = []
    let options = PHFetchOptions()
    options.predicate = NSPredicate(format: "mediaType == %d || mediaType == %d", PHAssetMediaType.image.rawValue, PHAssetMediaType.video.rawValue)
    PHAsset.fetchAssets(with: options).enumerateObjects { asset, _, _ in
        guard let resource = original(of: asset) else { return }
        let size = (resource.value(forKey: "fileSize") as? NSNumber)?.int64Value ?? 0
        guard size > 0, !resource.originalFilename.hasPrefix(".") else { return }
        let time = sendTime(created: asset.creationDate)
        out.append(Local(key: asset.localIdentifier, path: placeOf(created: asset.creationDate, name: resource.originalFilename), size: size, time: time))
    }
    return out
}

/// The core reads files through this: a piece of an asset's original, from a copy written to tmp/ (one at a time).
/// An original only in iCloud fails at once (no download) and is counted.
final class LibraryFiles: NSObject, HomepixcoreFilesProtocol {
    private let sizes: [String: Int64]
    private var copied: (key: String, url: URL)?
    private(set) var inICloud = Set<String>()

    init(_ files: [Local]) {
        sizes = Dictionary(files.map { ($0.key, $0.size) }, uniquingKeysWith: { a, _ in a })
    }

    deinit { if let copied { try? FileManager.default.removeItem(at: copied.url) } }

    func read(_ key: String?, offset: Int64, size: Int64) throws -> Data {
        guard let key else { throw CocoaError(.fileNoSuchFile) }
        if let listed = sizes[key], offset >= listed, copied?.key != key {
            return Data() // (past the end as listed: no copy made just to say so)
        }
        let url = try copy(key)
        let handle = try FileHandle(forReadingFrom: url)
        defer { try? handle.close() }
        try handle.seek(toOffset: UInt64(offset))
        return try handle.read(upToCount: Int(size)) ?? Data()
    }

    private func copy(_ key: String) throws -> URL {
        if let copied, copied.key == key { return copied.url }
        if let copied { try? FileManager.default.removeItem(at: copied.url) }
        copied = nil
        guard let asset = PHAsset.fetchAssets(withLocalIdentifiers: [key], options: nil).firstObject,
              let resource = original(of: asset) else { throw CocoaError(.fileNoSuchFile) }
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("sending-" + UUID().uuidString)
        let options = PHAssetResourceRequestOptions()
        options.isNetworkAccessAllowed = false
        let done = DispatchSemaphore(value: 0)
        var failure: Error?
        PHAssetResourceManager.default().writeData(for: resource, toFile: url, options: options) { error in
            failure = error
            done.signal()
        }
        done.wait()
        if let failure {
            try? FileManager.default.removeItem(at: url)
            inICloud.insert(key) // (not on this iPhone: only in iCloud)
            throw failure
        }
        copied = (key, url)
        return url
    }
}
