// SPDX-License-Identifier: AGPL-3.0-or-later
// The library: the HomePix page itself, in a web view on the core's way in. The page's Share and ☰ → Sending from
// this phone call the app (window.HomePixApp, put in before the page loads).
import Homepixcore
import SwiftUI
import UIKit
import WebKit

struct PageView: UIViewRepresentable {
    let core: HomepixcoreCore
    let address: String
    let onSettings: () -> Void

    func makeCoordinator() -> Coordinator { Coordinator(core: core, onSettings: onSettings) }

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        let bridge = """
        window.HomePixApp = {
          share: function (id) { window.webkit.messageHandlers.share.postMessage(String(id)); },
          settings: function () { window.webkit.messageHandlers.settings.postMessage(""); }
        };
        """
        config.userContentController.addUserScript(WKUserScript(source: bridge, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        config.userContentController.add(context.coordinator, name: "share")
        config.userContentController.add(context.coordinator, name: "settings")
        config.allowsInlineMediaPlayback = true
        let web = WKWebView(frame: .zero, configuration: config)
        web.allowsBackForwardNavigationGestures = true // (a swipe from the edge goes back in the page)
        web.navigationDelegate = context.coordinator
        if let url = URL(string: address) { web.load(URLRequest(url: url)) }
        return web
    }

    func updateUIView(_ web: WKWebView, context: Context) {}

    final class Coordinator: NSObject, WKScriptMessageHandler, WKNavigationDelegate {
        let core: HomepixcoreCore
        let onSettings: () -> Void

        init(core: HomepixcoreCore, onSettings: @escaping () -> Void) {
            self.core = core
            self.onSettings = onSettings
        }

        func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
            if message.name == "settings" { return onSettings() }
            guard message.name == "share", let id = message.body as? String else { return }
            let core = core
            DispatchQueue.global(qos: .userInitiated).async {
                let result = Result { try throwing { core.fetch(id, error: $0) } }
                DispatchQueue.main.async { Self.present(result, from: message.webView) }
            }
        }

        private static func present(_ result: Result<String, Error>, from web: WKWebView?) {
            guard let top = web?.window?.rootViewController.map(topmost) else { return }
            switch result {
            case .success(let json):
                guard let data = json.data(using: .utf8),
                      let got = try? JSONSerialization.jsonObject(with: data) as? [String: String],
                      let path = got["path"] else { return }
                let share = UIActivityViewController(activityItems: [URL(fileURLWithPath: path)], applicationActivities: nil)
                share.popoverPresentationController?.sourceView = web
                top.present(share, animated: true)
            case .failure(let error):
                let alert = UIAlertController(title: nil, message: error.localizedDescription, preferredStyle: .alert)
                alert.addAction(UIAlertAction(title: "OK", style: .default))
                top.present(alert, animated: true)
            }
        }

        private static func topmost(_ vc: UIViewController) -> UIViewController {
            var top = vc
            while let next = top.presentedViewController { top = next }
            return top
        }

        // Only the page itself in the view; any other place opens in Safari.
        func webView(_ web: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            guard let url = action.request.url, url.host != "127.0.0.1" else { return decisionHandler(.allow) }
            if action.navigationType == .linkActivated { UIApplication.shared.open(url) }
            decisionHandler(.cancel)
        }
    }
}
