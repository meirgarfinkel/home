// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import app.homeplay.resources.ic_note
import app.homeplay.resources.Res
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.LruCache
import androidx.compose.foundation.Image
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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import org.jetbrains.compose.resources.painterResource
import androidx.compose.ui.unit.Dp
import androidx.compose.foundation.background
import app.home.paper.LocalPaper
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runInterruptible
import okhttp3.Cache
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.IOException

/** The songs' pictures, from the phone's own files or the web (kept on the phone, up to 50 MB). */
private class Covers(private val context: Context) {
    private val client = OkHttpClient.Builder().cache(Cache(File(context.cacheDir, "covers"), 50L * 1024 * 1024)).build()
    private val ready =
        object : LruCache<String, Bitmap>(24 * 1024) {
            override fun sizeOf(key: String, value: Bitmap) = value.byteCount / 1024
        }

    fun ready(address: String, px: Int): Bitmap? = ready.get("$px $address")

    suspend fun load(address: String, px: Int): Bitmap? =
        ready(address, px) ?: try {
            runInterruptible(Dispatchers.IO) { picture(address, px) }?.also { ready.put("$px $address", it) }
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            null // (no picture, no connection: the note is shown)
        }

    private fun picture(address: String, px: Int): Bitmap? {
        val large = if (px > LARGE) WebSources.largeCover(address) else null
        return large?.let { runCatching { square(bytes(it), px) }.getOrNull() } ?: square(bytes(address), px)
    }

    private fun bytes(address: String): ByteArray {
        if (address.startsWith("content:")) {
            return context.contentResolver.openInputStream(Uri.parse(address))?.use { it.readBytes() } ?: throw IOException("No picture")
        }
        return client.newCall(Request.Builder().url(address).build()).execute().use {
            if (!it.isSuccessful) throw IOException("No picture: ${it.code}")
            it.body!!.bytes()
        }
    }

    /** The middle square, no larger than it needs to be. */
    private fun square(bytes: ByteArray, px: Int): Bitmap? {
        val size = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, size)
        var sample = 1
        while (minOf(size.outWidth, size.outHeight) / (sample * 2) >= px) sample *= 2
        val whole = BitmapFactory.decodeByteArray(bytes, 0, bytes.size, BitmapFactory.Options().apply { inSampleSize = sample }) ?: return null
        val side = minOf(whole.width, whole.height)
        return Bitmap.createBitmap(whole, (whole.width - side) / 2, (whole.height - side) / 2, side, side)
    }

    companion object {
        /** Beyond this many pixels a listed cover would be blurred. */
        const val LARGE = 300

        @Volatile private var one: Covers? = null

        fun get(context: Context) = one ?: synchronized(this) { one ?: Covers(context.applicationContext).also { one = it } }
    }
}

/** A song's picture, or a note until there is one. The song's title is always beside it, so it isn't read aloud. */
@Composable
fun Cover(address: String?, size: Dp, radius: Dp, modifier: Modifier = Modifier) {
    val look = LocalPaper.current
    val covers = Covers.get(LocalContext.current)
    val px = with(LocalDensity.current) { size.roundToPx() }
    var picture by remember(address, px) { mutableStateOf(address?.let { covers.ready(it, px) }) }
    LaunchedEffect(address, px) { if (picture == null && address != null) picture = covers.load(address, px) }
    Box(modifier.size(size).clip(RoundedCornerShape(radius)).background(look.well), Alignment.Center) {
        when (val p = picture) {
            null -> Icon(painterResource(Res.drawable.ic_note), null, Modifier.size(size * 0.4f), look.muted)
            else -> Image(p.asImageBitmap(), null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
        }
    }
}
