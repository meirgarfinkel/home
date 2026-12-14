// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import org.schabi.newpipe.extractor.MediaFormat
import org.schabi.newpipe.extractor.NewPipe
import org.schabi.newpipe.extractor.Page
import org.schabi.newpipe.extractor.ServiceList
import org.schabi.newpipe.extractor.playlist.PlaylistInfo
import org.schabi.newpipe.extractor.stream.DeliveryMethod
import org.schabi.newpipe.extractor.stream.StreamInfo
import org.schabi.newpipe.extractor.stream.StreamInfoItem
import java.io.IOException
import java.util.concurrent.ConcurrentHashMap

private val LINK = Regex("""https?://(?:music\.|www\.|m\.)?youtube\.com/\S*[?&]list=([A-Za-z0-9_-]+)""")
private val COVER = Regex("""(https://i\.ytimg\.com/vi/[A-Za-z0-9_-]+/).*""")
private val ADDRESS = Regex("""https?://(?:[a-z]+\.)?(?:youtube\.com|youtu\.be)/.*""")

/** Playlists and audio links from YouTube and YouTube Music, read by the NewPipe project's extractor. */
object YouTube : WebSource {
    override val name = "YouTube"

    private const val LINK_LIFETIME_MS = 3 * 60 * 60 * 1000L // YouTube's links last about 6 hours

    private class Link(val url: String, val expires: Long)

    private val links = ConcurrentHashMap<String, Link>()

    init {
        NewPipe.init(HttpDownloader())
    }

    override fun has(address: String) = ADDRESS.matches(address)

    override fun playlistLink(text: String): String? {
        val id = LINK.find(text)?.groupValues?.get(1) ?: return null
        // Automatic mixes never end, so they can't be read as a playlist. RDCLAK ones are ordinary YouTube Music playlists.
        if (id.startsWith("RD") && !id.startsWith("RDCLAK")) return null
        return "https://music.youtube.com/playlist?list=$id"
    }

    /** Playlists list covers only 188 pixels high. */
    override fun largeCover(cover: String) = COVER.matchEntire(cover)?.let { "${it.groupValues[1]}maxresdefault.jpg" }

    override fun playlistName(link: String): String = PlaylistInfo.getInfo(ServiceList.YouTube, link).name

    override fun playlist(link: String): Playlist {
        val info = PlaylistInfo.getInfo(ServiceList.YouTube, link)
        val items = info.relatedItems.toMutableList()
        var next: Page? = info.nextPage
        while (Page.isValid(next)) {
            val more = PlaylistInfo.getMoreItems(ServiceList.YouTube, link, next)
            items += more.items
            next = more.nextPage
        }
        return Playlist(info.name, items.map(::song))
    }

    private fun song(item: StreamInfoItem) =
        Song(item.url, item.name, item.uploaderName.orEmpty(), cover = item.thumbnails.maxByOrNull { it.width }?.url)

    /** Reused until it is about to expire. */
    override fun audioLink(songUrl: String): String {
        links[songUrl]?.let { if (it.expires > System.currentTimeMillis()) return it.url }
        val info =
            try {
                StreamInfo.getInfo(ServiceList.YouTube, songUrl)
            } catch (e: IOException) {
                throw e
            } catch (e: Exception) {
                throw IOException("Can't get the audio: ${e.message}", e) // the player only handles IOException
            }
        val direct = info.audioStreams.filter { it.isUrl && it.deliveryMethod == DeliveryMethod.PROGRESSIVE_HTTP }
        val best =
            direct.filter { it.format == MediaFormat.M4A }.maxByOrNull { it.averageBitrate }
                ?: direct.maxByOrNull { it.averageBitrate }
                ?: throw IOException("No playable audio for this song")
        links[songUrl] = Link(best.content, System.currentTimeMillis() + LINK_LIFETIME_MS)
        return best.content
    }

    override fun forget(songUrl: String) {
        links.remove(songUrl)
    }
}
