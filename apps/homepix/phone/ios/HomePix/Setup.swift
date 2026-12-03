// SPDX-License-Identifier: AGPL-3.0-or-later
// The first run (the phone app design): sign in with Tailscale, scan the code on the computer, say yes to sending;
// then the library.
import SwiftUI

enum SetupState: Equatable {
    case starting
    case signIn(String)
    case scan
    case askPhotos
    case library
}

/// Which screen shows, from the core's sign-in answer ("in", a link, or "" while starting), whether this phone is
/// paired, and whether sending was asked about.
func setupState(signIn: String, paired: Bool, askedPhotos: Bool) -> SetupState {
    if signIn == "" { return .starting }
    if signIn != "in" { return .signIn(signIn) }
    if !paired { return .scan }
    if !askedPhotos { return .askPhotos }
    return .library
}

struct SetupView: View {
    let state: SetupState
    let problem: String?
    let onSignIn: (String) -> Void
    let onScan: () -> Void
    let onSignOut: () -> Void
    let onPhotos: (Bool) -> Void

    var body: some View {
        VStack(spacing: 24) {
            Text("HomePix").font(.largeTitle)
            switch state {
            case .starting:
                Text("Starting…")
            case .signIn(let url):
                Line("HomePix reaches your computer through Tailscale. Use the Tailscale account your computer uses.")
                Button("Sign in with Tailscale") { onSignIn(url) }.buttonStyle(.borderedProminent)
            case .scan:
                Line("On your computer, open HomePix → ☰ → Use on your phone.")
                Button("Scan the code on your computer", action: onScan).buttonStyle(.borderedProminent)
            case .askPhotos:
                Line("Send new photos to HomePix? Everything on this iPhone goes to your library, then new photos, on Wi-Fi.")
                Button("Send new photos to HomePix") { onPhotos(true) }.buttonStyle(.borderedProminent)
                Button("Not now") { onPhotos(false) }
            case .library:
                EmptyView()
            }
            if let problem {
                Text(problem).foregroundStyle(.red).multilineTextAlignment(.center).frame(maxWidth: 420)
                if state == .scan { Button("Sign out of Tailscale", action: onSignOut) }
            }
        }
        .padding(32)
        .tint(Color(red: 173.0 / 255, green: 85.0 / 255, blue: 43.0 / 255)) // (the design system's accent)
    }
}

private struct Line: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View { Text(text).multilineTextAlignment(.center).frame(maxWidth: 420) }
}
