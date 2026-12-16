// SPDX-License-Identifier: AGPL-3.0-or-later
package app.home.paper

import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Paint
import androidx.compose.ui.graphics.asComposePaint
import org.jetbrains.skia.FilterBlurMode
import org.jetbrains.skia.MaskFilter

internal actual fun Modifier.ownTheEdges(): Modifier = this

internal actual fun softPaint(sigma: Float): Paint =
    org.jetbrains.skia.Paint().apply {
        isAntiAlias = true
        maskFilter = MaskFilter.makeBlur(FilterBlurMode.NORMAL, sigma)
    }.asComposePaint()
