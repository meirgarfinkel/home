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
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color

/** The design system's colours (packages/design/tokens): layer 0, ink, muted, the accent; light or dark as the
 * phone is. */
@Composable
fun HomeTheme(content: @Composable () -> Unit) {
    val dark = isSystemInDarkTheme()
    val scheme =
        remember(dark) {
            val css = Css(Tokens.base + if (dark) Tokens.night else Tokens.day)
            fun color(name: String) = Color(css.color("color-$name"))
            val start = if (dark) darkColorScheme() else lightColorScheme()
            start.copy(primary = color("accent-fill"), onPrimary = color("accent-on-fill"), background = color("layer-0"),
                surface = color("layer-0"), onBackground = color("ink"), onSurface = color("ink"), secondary = color("accent-text"))
        }
    MaterialTheme(colorScheme = scheme) {
        Surface(Modifier.fillMaxSize().background(scheme.background), color = scheme.background) { content() }
    }
}
