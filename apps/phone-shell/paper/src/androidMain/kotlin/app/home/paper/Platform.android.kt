// SPDX-License-Identifier: AGPL-3.0-or-later
package app.home.paper

import android.graphics.BlurMaskFilter
import androidx.compose.foundation.systemGestureExclusion
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Paint
import androidx.compose.ui.graphics.asComposePaint

internal actual fun softPaint(sigma: Float): Paint {
    val radius = (sigma - 0.5f) / 0.57735f // (Android's radius from the softness, sigma)
    val paint = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG)
    if (radius > 0) paint.maskFilter = BlurMaskFilter(radius, BlurMaskFilter.Blur.NORMAL)
    return paint.asComposePaint()
}

internal actual fun Modifier.ownTheEdges(): Modifier = systemGestureExclusion()
