// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.runtime.Composable
import platform.Foundation.NSLog

actual fun report(what: String, problem: Throwable) {
    NSLog("HomePlay: %@: %@", what, problem.toString())
}

/** The iPhone has no back button; each page has its own back arrow. */
@Composable
actual fun Back(enabled: Boolean, onBack: () -> Unit) {}
