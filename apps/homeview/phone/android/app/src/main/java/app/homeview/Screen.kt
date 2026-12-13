// SPDX-License-Identifier: AGPL-3.0-or-later
// window.HomeViewApp in the page: Full hides the phone's own bars (the status and navigation bars) so the picture
// fills the screen, and brings them back; a swipe from the edge shows them for a moment.
package app.homeview

import android.app.Activity
import android.webkit.JavascriptInterface
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat

class Screen(private val activity: Activity, private val onFull: (Boolean) -> Unit) {
    @JavascriptInterface
    fun fullscreen(on: Boolean) {
        activity.runOnUiThread {
            val bars = WindowCompat.getInsetsController(activity.window, activity.window.decorView)
            if (on) {
                bars.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                bars.hide(WindowInsetsCompat.Type.systemBars())
            } else {
                bars.show(WindowInsetsCompat.Type.systemBars())
            }
            onFull(on)
        }
    }
}
