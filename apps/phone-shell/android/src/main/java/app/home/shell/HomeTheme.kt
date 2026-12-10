// SPDX-License-Identifier: AGPL-3.0-or-later
package app.home.shell

import androidx.compose.foundation.background
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color

/** The design system's colours (packages/design/tokens): layer 0, ink, muted, the accent; light or dark as the
 * phone is. */
@Composable
fun HomeTheme(content: @Composable () -> Unit) {
    val accent = Color(0xFFAD552B)
    val scheme = if (isSystemInDarkTheme()) {
        darkColorScheme(primary = accent, onPrimary = Color(0xFFFFF3E8), background = Color(0xFF1B1C21), surface = Color(0xFF1B1C21),
            onBackground = Color(0xFFEEF0F2), onSurface = Color(0xFFEEF0F2), secondary = Color(0xFFEFB08C))
    } else {
        lightColorScheme(primary = accent, onPrimary = Color(0xFFFFF7EE), background = Color(0xFFE9EBED), surface = Color(0xFFE9EBED),
            onBackground = Color(0xFF1F2226), onSurface = Color(0xFF1F2226), secondary = Color(0xFF9C4824))
    }
    MaterialTheme(colorScheme = scheme) {
        Surface(Modifier.fillMaxSize().background(scheme.background), color = scheme.background) { content() }
    }
}
