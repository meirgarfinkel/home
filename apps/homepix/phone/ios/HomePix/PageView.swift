// SPDX-License-Identifier: AGPL-3.0-or-later
// The library: the HomePix page itself, in a web view on the core's way in. The page's Share (shareSized; shareMany
// for the timeline's selection) and ☰ → Sending from this phone call the app (window.HomePixApp, put in before the
// page loads), as Android's app does.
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
          share: function (id) { window.webkit.messageHandlers.share.postMessage({ ids: [String(id)], smaller: false }); },
          shareSized: function (id, smaller) { window.webkit.messageHandlers.share.postMessage({ ids: [String(id)], smaller: !!smaller }); },
          shareMany: function (idsJson, smaller) { window.webkit.messageHandlers.share.postMessage({ many: String(idsJson), smaller: !!smaller }); },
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
            guard message.name == "share", let body = message.body as? [String: Any] else { return }
            let smaller = body["smaller"] as? Bool ?? false
            let many = body["many"] as? String, id = (body["ids"] as? [String])?.first
            let core = core
            DispatchQueue.global(qos: .userInitiated).async {
                // One: the original, or (smaller) a 2,048 px JPEG, as Settings → Sharing from this phone says.
                // Several (the page sends at most 100): each the same way, in one share sheet.
                let result: Result<[String], Error> = Result {
                    if let many {
                        return try Self.paths(try throwing { core.fetchMany(many, smaller: smaller, error: $0) })
                    }
                    guard let id else { return [] }
                    return try Self.paths("[" + (try throwing { core.fetchSized(id, smaller: smaller, error: $0) }) + "]")
                }
                DispatchQueue.main.async { Self.present(result, from: message.webView) }
            }
        }

        /// The files the core fetched: its JSON [{path, type}].
        private static func paths(_ json: String) throws -> [String] {
            let got = try JSONSerialization.jsonObject(with: Data(json.utf8)) as? [[String: Any]] ?? []
            return got.compactMap { $0["path"] as? String }
        }

        private static func present(_ result: Result<[String], Error>, from web: WKWebView?) {
            guard let top = web?.window?.rootViewController.map(topmost) else { return }
            switch result {
            case .success(let paths):
                guard !paths.isEmpty else { return }
                let files = paths.map { URL(fileURLWithPath: $0) }
                let share = UIActivityViewController(activityItems: files, applicationActivities: nil)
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
