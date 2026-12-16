// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.util.Log
import androidx.activity.compose.BackHandler
import androidx.compose.runtime.Composable

actual fun report(what: String, problem: Throwable) {
    Log.w("HomePlay", what, problem)
}

@Composable
actual fun Back(enabled: Boolean, onBack: () -> Unit) = BackHandler(enabled, onBack)
