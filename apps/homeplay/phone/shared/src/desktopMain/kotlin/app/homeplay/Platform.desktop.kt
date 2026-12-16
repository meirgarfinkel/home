// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.runtime.Composable

actual fun report(what: String, problem: Throwable) {
    System.err.println("$what: $problem")
}

@Composable
actual fun Back(enabled: Boolean, onBack: () -> Unit) {}
