// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.LruCache
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import java.io.File
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runInterruptible
import okhttp3.Cache
import okhttp3.OkHttpClient
import okhttp3.Request

/** The songs' pictures, from the phone's own files or the web (kept on the phone, up to 50 MB). */
class Covers(private val context: Context) : Pictures {
    private val client = OkHttpClient.Builder().cache(Cache(File(context.cacheDir, "covers"), 50L * 1024 * 1024)).build()
    private val ready =
        object : LruCache<String, Bitmap>(24 * 1024) {
            override fun sizeOf(key: String, value: Bitmap) = value.byteCount / 1024
        }

    override fun ready(address: String, px: Int): ImageBitmap? = ready.get("$px $address")?.asImageBitmap()

    override suspend fun load(address: String, px: Int): ImageBitmap? =
        ready(address, px) ?: try {
            runInterruptible(Dispatchers.IO) { picture(address, px) }?.also { ready.put("$px $address", it) }?.asImageBitmap()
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
