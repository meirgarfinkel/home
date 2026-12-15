// SPDX-License-Identifier: AGPL-3.0-or-later
package app.home.shell

import android.annotation.SuppressLint
import android.content.Intent
import android.net.Uri
import android.view.View
import android.view.ViewGroup
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView
import kotlin.concurrent.thread
import org.json.JSONObject

/** The app's page itself, in a web view on the core's way in (address: http://127.0.0.1:<port>/<secret>/). Links
 * elsewhere open in the browser; Back goes back a page, then leaves; the page's file buttons open the phone's own
 * file picker. [bridge], if given, is window.[bridgeName]. [updates], if given, is window.HomeAppUpdates: the page's
 * Settings shows the phone app's own version and its update (design/AppUpdateOffer.tsx). */
@SuppressLint("SetJavaScriptEnabled", "JavascriptInterface")
@Composable
fun WebPage(
    address: String,
    modifier: Modifier = Modifier,
    bridgeName: String? = null,
    bridge: Any? = null,
    updates: AppUpdates? = null,
) {
    val activity = LocalActivity.current ?: return
    val chosen = remember { arrayOfNulls<ValueCallback<Array<Uri>>>(1) } // (the page's waiting file button)
    val pick = rememberLauncherForActivityResult(ActivityResultContracts.GetMultipleContents()) { uris ->
        chosen[0]?.onReceiveValue(uris.toTypedArray()) // (none: the button is told so, and works again)
        chosen[0] = null
    }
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
            webChromeClient = object : WebChromeClient() {
                override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
                    chosen[0]?.onReceiveValue(null)
                    chosen[0] = callback
                    val type = params.acceptTypes.firstOrNull { it.contains('/') } ?: "*/*"
                    runCatching { pick.launch(type) }.onFailure { chosen[0] = null; callback.onReceiveValue(null) }
                    return true
                }
            }
            if (bridge != null && bridgeName != null) addJavascriptInterface(bridge, bridgeName)
            if (updates != null) addJavascriptInterface(UpdatesBridge(this, updates), "HomeAppUpdates")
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

/** window.HomeAppUpdates: version() at once; check() and update() answer later, as a "home-app-update" event whose
 * detail is {offer, said}: the newer version offered (null: this is the newest), and what to tell the person. */
private class UpdatesBridge(private val web: WebView, private val updates: AppUpdates) {
    @Volatile private var offer: AppUpdates.Offer? = null

    @JavascriptInterface
    fun version(): String = updates.version

    @JavascriptInterface
    fun check() = work {
        offer = updates.check()
        tell(AppUpdates.refused?.also { AppUpdates.refused = null } ?: if (offer == null) "This is the newest version." else null)
    }

    @JavascriptInterface
    fun update() = work {
        val chosen = offer ?: updates.check().also { offer = it } ?: return@work tell("This is the newest version.")
        updates.install(chosen)
        tell("Android asks you to confirm the update.")
    }

    private fun work(job: () -> Unit) {
        thread(name = "app-update") { runCatching(job).onFailure { tell(it.message ?: "Couldn't update.") } }
    }

    private fun tell(said: String?) {
        val detail = JSONObject().put("offer", offer?.version ?: JSONObject.NULL).put("said", said ?: JSONObject.NULL)
        web.post { web.evaluateJavascript("window.dispatchEvent(new CustomEvent('home-app-update',{detail:$detail}))", null) }
    }
}
