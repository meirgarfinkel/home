// SPDX-License-Identifier: AGPL-3.0-or-later
// The library: the HomePix page itself, in a web view on the core's way in. The page's Share calls the app
// (window.HomePixApp.shareSized; shareMany for several), which has the core fetch the photo and opens Android's share menu; ☰'s Sending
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
import app.home.shell.AppUpdates
import app.home.shell.WebPage
import app.homepix.homepixcore.Core
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

@Composable
fun LibraryPage(core: Core, address: String, onSettings: () -> Unit, modifier: Modifier = Modifier) {
    val activity = LocalActivity.current ?: return
    val bridge = remember { Bridge(activity, core, onSettings) }
    val updates = remember { AppUpdates(activity, "homepix-android") }
    WebPage(address, modifier, bridgeName = "HomePixApp", bridge = bridge, updates = updates)
}

/** window.HomePixApp in the page. */
private class Bridge(private val activity: Activity, private val core: Core, private val onSettings: () -> Unit) {
    /** ☰ → Sending from this phone. */
    @JavascriptInterface
    fun settings() = activity.runOnUiThread(onSettings)

    /** Share, as the page asks in older versions: the original. */
    @JavascriptInterface
    fun share(id: String) = shareSized(id, false)

    /** Share: the original, or (smaller) a 2,048 px JPEG, as Settings → Sharing from this phone says. It says
     * "Getting the photo…" at once: the photo comes from the computer before the share menu can open. */
    @JavascriptInterface
    fun shareSized(id: String, smaller: Boolean) {
        activity.runOnUiThread { Toast.makeText(activity, "Getting the photo…", Toast.LENGTH_SHORT).show() }
        Thread {
            val shared = runCatching { JSONObject(core.fetchSized(id, smaller)) }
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

    /** Share several (the timeline's selection; the page sends at most 100), each as shareSized would, in one
     * share menu. */
    @JavascriptInterface
    fun shareMany(idsJson: String, smaller: Boolean) {
        val n = runCatching { JSONArray(idsJson).length() }.getOrDefault(0)
        activity.runOnUiThread { Toast.makeText(activity, "Getting $n photos…", Toast.LENGTH_SHORT).show() }
        Thread {
            val shared = runCatching { JSONArray(core.fetchMany(idsJson, smaller)) }
            activity.runOnUiThread {
                shared.onSuccess { got ->
                    val uris = ArrayList<Uri>()
                    val types = mutableSetOf<String>()
                    for (i in 0 until got.length()) {
                        val one = got.getJSONObject(i)
                        uris += FileProvider.getUriForFile(activity, "app.homepix.files", File(one.getString("path")))
                        types += one.optString("type").ifEmpty { "application/octet-stream" }
                    }
                    val send = Intent(Intent.ACTION_SEND_MULTIPLE).apply {
                        type = types.singleOrNull() ?: if (types.all { it.startsWith("image/") }) "image/*" else "*/*"
                        putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris)
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    activity.startActivity(Intent.createChooser(send, null))
                }.onFailure { e ->
                    Toast.makeText(activity, e.message ?: "Couldn't share these photos.", Toast.LENGTH_LONG).show()
                }
            }
        }.start()
    }
}
