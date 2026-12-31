// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import com.metrolist.innertubex.InnerTube
import com.metrolist.innertubex.cipher.PlayerConfigRepository
import com.metrolist.innertubex.cipher.RemotePlayerConfigStore
import com.metrolist.innertubex.cipher.YouTubeCipherService
import com.metrolist.innertubex.extraction.AudioQuality
import com.metrolist.innertubex.extraction.ContentHints
import com.metrolist.innertubex.extraction.InnerTubeExtractor
import com.metrolist.innertubex.extraction.YtConfigParserImpl
import com.metrolist.innertubex.models.YouTubeLocale
import com.metrolist.innertubex.pages.PageContinuation
import com.metrolist.innertubex.pages.SearchFilter
import com.metrolist.innertubex.pages.SongItem
import com.metrolist.innertubex.pages.moreItems
import com.metrolist.innertubex.pages.playlistPage
import com.metrolist.innertubex.pages.searchPage
import com.metrolist.innertubex.pages.watchQueue
import io.ktor.client.HttpClient

/** A song's audio: where to read it, and the song's own length ([lengthMs], when the platform gives it). */
data class Audio(
    val url: String,
    val headers: Map<String, String>,
    val expiresAtMs: Long?,
    val lengthBytes: Long?,
    val lengthMs: Long? = null,
)

/**
 * The phone's language as YouTube takes it: a tag's private part and its unit or calendar settings (`-u-…`, such as
 * metric units) make YouTube refuse every request, and a missing country is the US.
 */
fun plainLocale(locale: YouTubeLocale): YouTubeLocale {
    val tag = locale.hl.replace('_', '-').split("-u-", "-x-", "-t-").first().ifBlank { "en" }
    return YouTubeLocale(locale.gl.ifBlank { "US" }, tag)
}

/** HomePlay's song from YouTube Music's. */
fun songOf(item: SongItem) =
    Song(YouTubeLinks.songAddress(item.id), item.title, item.artists.joinToString(", ") { it.name }, item.album?.name.orEmpty(), cover = item.thumbnail)

/**
 * YouTube Music, read by InnerTubeX (GPL-3.0): HomePlay's songs in and out, none of the library's types. Every call
 * uses the network and may throw; the caller owns [http].
 */
class Music(http: HttpClient) {
    private val tube = InnerTube(httpClient = http).apply { locale = plainLocale(locale) }
    private val extractor by lazy {
        val configs = RemotePlayerConfigStore(httpClient = tube.httpClient, repository = PlayerConfigRepository.disabled())
        val cipher = YouTubeCipherService(tube.httpClient, configs)
        InnerTubeExtractor(YtConfigParserImpl(tube.httpClient, tube, configs, cipherService = cipher), cipher, tube)
    }

    /** Songs only, as YouTube Music's own search finds them. */
    suspend fun search(words: String): List<Song> = tube.searchPage(words, SearchFilter.SONGS).items.filterIsInstance<SongItem>().map(::songOf)

    /** An ordinary playlist with all its songs; an endless one (a Mix) with its first page, named after its first song. */
    suspend fun playlist(link: String): Playlist {
        val id = YouTubeLinks.listId(link) ?: throw IllegalArgumentException("Not a playlist: $link")
        if (YouTubeLinks.endless(link)) {
            val songs = tube.watchQueue(playlistId = id).items.items.map(::songOf)
            return Playlist(songs.firstOrNull()?.let { "${it.title} radio" } ?: "Radio", songs)
        }
        val page = tube.playlistPage(id) ?: throw IllegalStateException("No such playlist")
        val songs = page.items.items.filterIsInstance<SongItem>().map(::songOf).toMutableList()
        var next: PageContinuation? = page.items.continuation
        while (next != null) {
            val more = tube.moreItems(next)
            songs += more.items.filterIsInstance<SongItem>().map(::songOf)
            next = more.continuation
        }
        return Playlist(page.playlist.title, songs)
    }

    /** The first page of [after]'s own radio, so that a radio drifts from song to song. */
    suspend fun more(after: Song): List<Song> {
        val video = YouTubeLinks.videoId(after.address) ?: return emptyList()
        return tube.watchQueue(videoId = video, playlistId = "RDAMVM$video").items.items.map(::songOf)
    }

    /** The song's best audio, without video. */
    suspend fun audio(songAddress: String): Audio {
        val video = YouTubeLinks.videoId(songAddress) ?: throw IllegalArgumentException("Not a song: $songAddress")
        val stream = extractor.extract(video, songAudio, audioQuality = phoneAudio)
        if (stream == null || stream.audioUrl.isBlank()) throw IllegalStateException("No playable audio for this song")
        return Audio(
            stream.audioUrl,
            stream.headers,
            stream.expiresAt?.toEpochMilliseconds(),
            stream.contentLengthBytes,
            stream.mediaMetadata?.durationSeconds?.let { it * 1000 },
        )
    }
}

/**
 * What a song's audio may be: a link to one file the player reads in ranges. YouTube's own streaming (SABR, a `sabr://`
 * address) and HLS are left out: InnerTubeX allows both unless told not to, and the phones' players read neither.
 */
val songAudio =
    ContentHints(wantVideo = false).withStreamCapabilities(
        allowHls = false,
        allowSabr = false,
        allowBoundedRange = true,
        allowProgressive = true,
        allowWebmVideo = false,
    )

/** The audio the phone can play: Android any (the best is Opus), the iPhone only AAC in MP4. */
expect val phoneAudio: AudioQuality

/** The phone's own way to the web, for [Music]. */
expect fun webClient(): HttpClient
