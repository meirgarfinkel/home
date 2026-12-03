// SPDX-License-Identifier: AGPL-3.0-or-later
// homepix on the iPhone: the first-run screens, then the library (the page), and the app's own settings.
import Photos
import SafariServices
import SwiftUI

@main
struct HomePixApp: App {
    init() { Sending.register() }

    var body: some Scene {
        WindowGroup { Root() }
    }
}

private struct Root: View {
    @Environment(\.scenePhase) private var phase
    @AppStorage("askedPhotos") private var asked = false
    @State private var state: SetupState = .starting
    @State private var problem: String?
    @State private var address: String?
    @State private var scanning = false
    @State private var settings = false
    @State private var signInURL: URL?

    var body: some View {
        Group {
            if state == .library, let address, let core = try? CoreHolder.get() {
                PageView(core: core, address: address) { settings = true }.ignoresSafeArea(edges: .bottom)
            } else {
                SetupView(state: state, problem: problem, onSignIn: { signInURL = URL(string: $0) }, onScan: { scanning = true },
                          onSignOut: signOut, onPhotos: photos)
            }
        }
        .sheet(isPresented: $scanning) {
            Scanner(onCode: pair, onCancel: { scanning = false }).ignoresSafeArea()
        }
        .sheet(isPresented: $settings) { AppSettingsView(onSignOut: signOut, onDone: { settings = false }) }
        .sheet(item: $signInURL) { SafariView(url: $0).ignoresSafeArea() }
        .task(id: asked) { await watch() }
        .onChange(of: phase) { now in
            if now == .active { Sending.schedule(); Sending.now() } // (sent at once whenever the app is open)
            if now == .background { Sending.schedule() }
        }
    }

    @MainActor
    private func watch() async {
        while !Task.isCancelled {
            let next: SetupState = await Task.detached { [asked] in
                guard let core = try? CoreHolder.get() else { return .starting }
                return setupState(signIn: core.signIn(), paired: core.paired(), askedPhotos: asked)
            }.value
            if next != state { problem = nil }
            state = next
            if case .signIn = next {} else { signInURL = nil } // (signed in: the sign-in page closes)
            if next == .library, address == nil {
                address = await Task.detached { try? CoreHolder.get().pageAddressNow() }.value
            }
            try? await Task.sleep(nanoseconds: next == .library ? 5_000_000_000 : 1_000_000_000)
        }
    }

    private func pair(_ code: String) {
        scanning = false
        Task.detached {
            let failed: String?
            do {
                let core = try CoreHolder.get()
                _ = try throwing { core.pair(code, error: $0) }
                failed = nil
            } catch {
                failed = error.localizedDescription
            }
            await MainActor.run { problem = failed }
        }
    }

    private func photos(_ yes: Bool) {
        UserDefaults.standard.set(yes, forKey: "sending")
        asked = true
        if yes { PHPhotoLibrary.requestAuthorization(for: .readWrite) { _ in Sending.schedule(); Sending.now() } }
    }

    private func signOut() {
        Sending.stop()
        UserDefaults.standard.set(false, forKey: "sending")
        Sending.schedule()
        settings = false
        address = nil
        Task.detached { try? CoreHolder.get().signOut() }
    }
}

extension URL: @retroactive Identifiable {
    public var id: String { absoluteString }
}

/// The Tailscale sign-in page, in the app.
private struct SafariView: UIViewControllerRepresentable {
    let url: URL
    func makeUIViewController(context: Context) -> SFSafariViewController { SFSafariViewController(url: url) }
    func updateUIViewController(_ vc: SFSafariViewController, context: Context) {}
}
