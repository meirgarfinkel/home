// SPDX-License-Identifier: AGPL-3.0-or-later
// The library: the HomePix page itself, in a web view on the core's way in. The page's Share calls the app
// (window.HomePixApp.share), which has the core fetch the original and opens Android's share menu; ☰'s Sending
// from this phone calls window.HomePixApp.settings.
package app.homepix

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.view.View
import android.view.ViewGroup
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.FileProvider
import app.homepix.homepixcore.Core
import org.json.JSONObject
import java.io.File

@SuppressLint("SetJavaScriptEnabled")
@Composable
fun LibraryPage(core: Core, address: String, onSettings: () -> Unit, modifier: Modifier = Modifier) {
    val activity = LocalActivity.current ?: return
    val web = remember {
        WebView(activity).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.mediaPlaybackRequiresUserGesture = false
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                    if (request.url.host == "127.0.0.1") return false
                    runCatching { activity.startActivity(Intent(Intent.ACTION_VIEW, request.url)) } // (elsewhere: the browser)
                    return true
                }
            }
            addJavascriptInterface(Bridge(activity, core, onSettings), "HomePixApp")
            // Full size before the page loads: loaded while it has no size yet, the web view gives the page's
            // screen-height units (vh, dvh) as 0, and the page collapses to nothing.
            layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            addOnLayoutChangeListener(object : View.OnLayoutChangeListener {
                override fun onLayoutChange(v: View, l: Int, t: Int, r: Int, b: Int, ol: Int, ot: Int, or: Int, ob: Int) {
                    if (b - t <= 0) return
                    removeOnLayoutChangeListener(this)
                    loadUrl(address)
                }
            })
        }
    }
    BackHandler { if (web.canGoBack()) web.goBack() else activity.finish() }
    AndroidView(factory = { web }, modifier = modifier.fillMaxSize())
}

/** window.HomePixApp in the page. */
private class Bridge(private val activity: Activity, private val core: Core, private val onSettings: () -> Unit) {
    /** ☰ → Sending from this phone. */
    @JavascriptInterface
    fun settings() = activity.runOnUiThread(onSettings)

    @JavascriptInterface
    fun share(id: String) {
        Thread {
            val shared = runCatching { JSONObject(core.fetch(id)) }
            activity.runOnUiThread {
                shared.onSuccess { got ->
                    val uri: Uri = FileProvider.getUriForFile(activity, "app.homepix.files", File(got.getString("path")))
                    val send = Intent(Intent.ACTION_SEND).apply {
                        type = got.optString("type").ifEmpty { "application/octet-stream" }
                        putExtra(Intent.EXTRA_STREAM, uri)
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    activity.startActivity(Intent.createChooser(send, null))
                }.onFailure { e ->
                    Toast.makeText(activity, e.message ?: "Couldn't share this photo.", Toast.LENGTH_LONG).show()
                }
            }
        }.start()
    }
}
