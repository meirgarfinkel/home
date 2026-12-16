// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlin.time.Clock

const val USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0"

/** YouTube Music: the shared reader ([Music], over InnerTubeX), its audio links kept until they are about to expire. */
object YouTube : WebSource {
    override val name = "YouTube"

    private const val LINK_LIFETIME_MS = 3 * 60 * 60 * 1000L // used when YouTube doesn't say; its links last ~6 hours
    private const val MARGIN_MS = 10 * 60 * 1000L

    private val music by lazy { Music(webClient()) }
    private val links = mutableMapOf<String, Audio>()
    private val lock = Mutex()

    override fun has(address: String) = YouTubeLinks.has(address)

    override fun playlistLink(text: String) = YouTubeLinks.playlistLink(text)

    override fun endless(link: String) = YouTubeLinks.endless(link)

    override fun radioLink(songUrl: String) = YouTubeLinks.radioLink(songUrl)

    override fun largeCover(cover: String) = YouTubeLinks.largeCover(cover)

    override suspend fun playlistName(link: String) = reading { music.playlist(link).name }

    override suspend fun playlist(link: String) = reading { music.playlist(link) }

    override suspend fun more(link: String, after: Song) = reading { music.more(after) }

    override suspend fun search(words: String) = reading { music.search(words) }

    /** Reused until it is about to expire. */
    override suspend fun audio(songUrl: String): Audio {
        val now = Clock.System.now().toEpochMilliseconds()
        lock.withLock { links[songUrl] }?.let { if ((it.expiresAtMs ?: 0) - MARGIN_MS > now) return it }
        val audio = reading { music.audio(songUrl) }
        val kept = audio.copy(expiresAtMs = audio.expiresAtMs ?: (now + LINK_LIFETIME_MS))
        lock.withLock { links[songUrl] = kept }
        return kept
    }

    override suspend fun forget(songUrl: String) {
        lock.withLock { links.remove(songUrl) }
    }

    private suspend fun <T> reading(read: suspend () -> T): T =
        try {
            withContext(Dispatchers.Default) { read() } // (reading the pages is work, kept off the screen's thread)
        } catch (e: CancellationException) {
            throw e
        } catch (e: WebProblem) {
            throw e
        } catch (e: Exception) {
            report("YouTube reading failed", e)
            throw WebProblem("YouTube: ${e.message}", e)
        }
}
