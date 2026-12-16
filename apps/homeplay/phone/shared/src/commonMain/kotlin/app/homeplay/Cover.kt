// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Dp
import app.home.paper.LocalPaper
import app.homeplay.resources.Res
import app.homeplay.resources.ic_note
import org.jetbrains.compose.resources.painterResource

/** The songs' pictures, from the phone's own files or the web: each phone's own. */
interface Pictures {
    /** Already loaded, at [px] pixels square. */
    fun ready(address: String, px: Int): ImageBitmap?

    /** Null if there is none, or no connection. */
    suspend fun load(address: String, px: Int): ImageBitmap?
}

/** No pictures at all: every song shows the note. */
object NoPictures : Pictures {
    override fun ready(address: String, px: Int): ImageBitmap? = null

    override suspend fun load(address: String, px: Int): ImageBitmap? = null
}

val LocalPictures = staticCompositionLocalOf<Pictures> { NoPictures }

/** A song's picture, or a note until there is one. The song's title is always beside it, so it isn't read aloud. */
@Composable
fun Cover(address: String?, size: Dp, radius: Dp, modifier: Modifier = Modifier) {
    val look = LocalPaper.current
    val covers = LocalPictures.current
    val px = with(LocalDensity.current) { size.roundToPx() }
    var picture by remember(address, px) { mutableStateOf(address?.let { covers.ready(it, px) }) }
    LaunchedEffect(address, px) { if (picture == null && address != null) picture = covers.load(address, px) }
    Box(modifier.size(size).clip(RoundedCornerShape(radius)).background(look.well), Alignment.Center) {
        when (val p = picture) {
            null -> Icon(painterResource(Res.drawable.ic_note), null, Modifier.size(size * 0.4f), look.muted)
            else -> Image(p, null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
        }
    }
}
