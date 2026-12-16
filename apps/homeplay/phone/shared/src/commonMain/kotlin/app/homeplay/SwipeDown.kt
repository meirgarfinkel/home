// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.animation.core.animate
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.offset
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.nestedscroll.NestedScrollConnection
import androidx.compose.ui.input.nestedscroll.NestedScrollSource
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.Velocity
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt

/**
 * A page that follows a swipe down and closes when let go far enough or flicked; otherwise it goes back up. The list in
 * it scrolls as ever: only a swipe that starts with the list at its top moves the page.
 */
@Composable
fun SwipeDownToClose(open: Boolean, onClose: () -> Unit, content: @Composable () -> Unit) {
    val close by rememberUpdatedState(onClose)
    val flick = with(LocalDensity.current) { 500.dp.toPx() } // (in a second)
    var down by remember { mutableFloatStateOf(0f) }
    var height by remember { mutableFloatStateOf(0f) }
    suspend fun back() = animate(down, 0f) { value, _ -> down = value }
    LaunchedEffect(open) { if (open && down > 0) back() } // (opened again while it was still closing)
    val swipe =
        remember(flick) {
            object : NestedScrollConnection {
                private var fromTop: Boolean? = null

                override fun onPreScroll(available: Offset, source: NestedScrollSource): Offset {
                    if (source != NestedScrollSource.UserInput || down <= 0 || available.y >= 0) return Offset.Zero
                    val up = available.y.coerceAtLeast(-down)
                    down += up
                    return Offset(0f, up)
                }

                override fun onPostScroll(consumed: Offset, available: Offset, source: NestedScrollSource): Offset {
                    if (source != NestedScrollSource.UserInput) return Offset.Zero
                    val moves = fromTop ?: (consumed.y == 0f).also { fromTop = it }
                    if (!moves || available.y <= 0) return Offset.Zero
                    down += available.y
                    return Offset(0f, available.y)
                }

                override suspend fun onPreFling(available: Velocity): Velocity {
                    fromTop = null
                    if (down <= 0) return Velocity.Zero
                    if (available.y > flick || (down > height / 5 && available.y > -flick)) close() else back()
                    return available
                }
            }
        }
    Box(Modifier.onSizeChanged { height = it.height.toFloat() }.offset { IntOffset(0, down.roundToInt()) }.nestedScroll(swipe)) { content() }
}
