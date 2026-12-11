// SPDX-License-Identifier: AGPL-3.0-or-later
// window.HomeDocsApp in the page: a quote's file name opens its document (the open-source design). Android's web
// view can't show a PDF, so the core fetches the document and the phone's own app for its kind opens it.
package app.homedocs

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.webkit.JavascriptInterface
import android.widget.Toast
import androidx.core.content.FileProvider
import org.json.JSONObject
import java.io.File

class Documents(private val activity: Activity) {
    @JavascriptInterface
    fun open(id: String) {
        activity.runOnUiThread { Toast.makeText(activity, "Getting the document…", Toast.LENGTH_SHORT).show() }
        Thread {
            val got = runCatching { JSONObject(CoreHolder.get(activity).fetchDocument(id)) }
            activity.runOnUiThread {
                got.onSuccess { doc ->
                    val uri = FileProvider.getUriForFile(activity, "app.homedocs.files", File(doc.getString("path")))
                    val view = Intent(Intent.ACTION_VIEW).apply {
                        setDataAndType(uri, doc.optString("type").ifEmpty { "application/octet-stream" })
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    try {
                        activity.startActivity(view)
                    } catch (_: ActivityNotFoundException) {
                        Toast.makeText(activity, "No app on this phone opens this kind of document.", Toast.LENGTH_LONG)
                            .show()
                    }
                }.onFailure { e ->
                    Toast.makeText(activity, e.message ?: "Couldn't open this document.", Toast.LENGTH_LONG).show()
                }
            }
        }.start()
    }
}
