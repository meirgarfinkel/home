// SPDX-License-Identifier: AGPL-3.0-or-later
// HomePlay on the iPhone: the whole app is the shared Kotlin code (apps/homeplay/phone/shared), shown here.
import HomePlayShared
import SwiftUI
import UIKit

struct SharedScreen: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController { IosPartsKt.MainViewController() }

    func updateUIViewController(_ controller: UIViewController, context: Context) {}
}

@main
struct HomePlayApp: App {
    var body: some Scene {
        WindowGroup {
            SharedScreen().ignoresSafeArea()
        }
    }
}
