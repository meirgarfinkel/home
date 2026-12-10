// SPDX-License-Identifier: AGPL-3.0-or-later
// The library: the HomePix page itself, in a web view on the core's way in. The page's Share calls the app
// (window.HomePixApp.share), which has the core fetch the original and opens Android's share menu; ☰'s Sending
// from this phone calls window.HomePixApp.settings.
package app.homepix

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.webkit.JavascriptInterface
import android.widget.Toast
import androidx.activity.compose.LocalActivity
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.core.content.FileProvider
import app.home.shell.WebPage
import app.homepix.homepixcore.Core
import org.json.JSONObject
import java.io.File

@Composable
fun LibraryPage(core: Core, address: String, onSettings: () -> Unit, modifier: Modifier = Modifier) {
    val activity = LocalActivity.current ?: return
    val bridge = remember { Bridge(activity, core, onSettings) }
    WebPage(address, modifier, bridgeName = "HomePixApp", bridge = bridge)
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
