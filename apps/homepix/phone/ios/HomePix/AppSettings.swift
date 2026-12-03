// SPDX-License-Identifier: AGPL-3.0-or-later
// The app's own settings (☰ → Sending from this phone): sending on or off, mobile data, what was sent last and any
// problem in words, how many photos are only in iCloud, Send now, sign out.
import Foundation
import Photos
import SwiftUI

/// What sending is doing, in words.
func sendingWords(status: String?, problem: String?, inICloud: Int, now: Date = Date()) -> [String] {
    var out: [String] = []
    let s = status.flatMap { $0.data(using: .utf8) }.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
    if let s, s["sending"] as? Bool == true { out.append("Sending: \(s["left"] as? Int ?? 0) left") }
    if let last = s?["lastSent"] as? Double, last > 0 {
        let ago = RelativeDateTimeFormatter().localizedString(for: Date(timeIntervalSince1970: last), relativeTo: now)
        out.append("Last sent \(ago)")
    }
    if let p = [problem, s?["problem"] as? String].compactMap({ $0 }).first(where: { !$0.isEmpty }) { out.append(p) }
    if inICloud > 0 { out.append("\(inICloud) \(inICloud == 1 ? "photo is" : "photos are") only in iCloud, so not sent") }
    if out.isEmpty { out.append("Nothing sent yet") }
    return out
}

struct AppSettingsView: View {
    let onSignOut: () -> Void
    let onDone: () -> Void
    @AppStorage("sending") private var sending = false
    @AppStorage("mobileData") private var mobileData = false
    @State private var words: [String] = []
    private let tick = Timer.publish(every: 2, on: .main, in: .common).autoconnect()

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Toggle("Send new photos to HomePix", isOn: $sending)
                    Toggle("Use mobile data too", isOn: $mobileData)
                } footer: {
                    Text(mobileData ? "Sends on any network." : "Sends on Wi-Fi only.")
                }
                Section {
                    ForEach(words, id: \.self) { Text($0) }
                    if sending { Button("Send now") { Sending.now() } }
                }
                Section { Button("Sign out of Tailscale", role: .destructive, action: onSignOut) }
            }
            .navigationTitle("Sending from this phone")
            .toolbar { Button("Done", action: onDone) }
        }
        .onChange(of: sending) { on in
            if on { PHPhotoLibrary.requestAuthorization(for: .readWrite) { _ in Sending.schedule(); Sending.now() } } else { Sending.stop(); Sending.schedule() }
        }
        .onReceive(tick) { _ in refresh() }
        .onAppear(perform: refresh)
    }

    private func refresh() {
        let d = UserDefaults.standard
        let live = try? CoreHolder.get().status()
        let liveHasNews = live.flatMap { $0.data(using: .utf8) }.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
            .map { ($0["sending"] as? Bool == true) || (($0["lastSent"] as? Double ?? 0) > 0) } ?? false
        words = sendingWords(status: liveHasNews ? live : d.string(forKey: "lastStatus"), problem: d.string(forKey: "problem"), inICloud: d.integer(forKey: "inICloud"))
    }
}
