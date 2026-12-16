// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.util.Log
import kotlinx.coroutines.runBlocking
import java.io.IOException
import java.util.concurrent.ConcurrentHashMap

const val USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0"

/** YouTube Music on this phone: the shared reader ([Music], over InnerTubeX), called off the main thread. */
object YouTube : WebSource {
    override val name = "YouTube"

    private const val LINK_LIFETIME_MS = 3 * 60 * 60 * 1000L // used when YouTube doesn't say; its links last ~6 hours
    private const val MARGIN_MS = 10 * 60 * 1000L

    private val music by lazy { Music(webClient()) }
    private val links = ConcurrentHashMap<String, Audio>()

    override fun has(address: String) = YouTubeLinks.has(address)

    override fun playlistLink(text: String) = YouTubeLinks.playlistLink(text)

    override fun endless(link: String) = YouTubeLinks.endless(link)

    override fun radioLink(songUrl: String) = YouTubeLinks.radioLink(songUrl)

    override fun largeCover(cover: String) = YouTubeLinks.largeCover(cover)

    override fun playlistName(link: String) = reading { music.playlist(link).name }

    override fun playlist(link: String) = reading { music.playlist(link) }

    override fun more(link: String, after: Song) = reading { music.more(after) }

    override fun search(words: String) = reading { music.search(words) }

    /** Reused until it is about to expire. */
    override fun audio(songUrl: String): Audio {
        val now = System.currentTimeMillis()
        links[songUrl]?.let { if ((it.expiresAtMs ?: 0) - MARGIN_MS > now) return it }
        val audio = reading { music.audio(songUrl) }
        val kept = audio.copy(expiresAtMs = audio.expiresAtMs ?: (now + LINK_LIFETIME_MS))
        links[songUrl] = kept
        return kept
    }

    override fun forget(songUrl: String) {
        links.remove(songUrl)
    }

    /** The callers only handle IOException. */
    private fun <T> reading(read: suspend () -> T): T =
        try {
            runBlocking { read() }
        } catch (e: IOException) {
            Log.w("HomePlay", "YouTube reading failed", e)
            throw e
        } catch (e: Exception) {
            Log.w("HomePlay", "YouTube reading failed", e)
            throw IOException("YouTube: ${e.message}", e)
        }
}
