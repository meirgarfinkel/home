// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.schabi.newpipe.extractor.ServiceList
import org.schabi.newpipe.extractor.playlist.PlaylistInfoItem
import org.schabi.newpipe.extractor.search.SearchInfo
import java.net.HttpURLConnection
import java.net.URI

/** Against the real YouTube: run with ./gradlew test -Plive */
class YouTubeLiveTest {
    @Before fun onlyWhenAsked() = assumeTrue(System.getProperty("live").toBoolean())

    private fun findPlaylist(): String {
        YouTube // sets up the extractor
        val query = ServiceList.YouTube.searchQHFactory.fromQuery("classical piano", listOf("playlists"), "")
        val found = SearchInfo.getInfo(ServiceList.YouTube, query).relatedItems.filterIsInstance<PlaylistInfoItem>()
        val id = found.first { it.streamCount > 3 }.url.substringAfter("list=").substringBefore("&")
        return "https://music.youtube.com/playlist?list=$id"
    }

    @Test fun `a YouTube Music playlist's first songs download in full`() {
        val playlist = YouTube.playlist(findPlaylist())
        println("${playlist.name}: ${playlist.songs.size} songs, first cover ${playlist.songs.first().cover}")
        assertTrue(playlist.songs.size > 3)
        val failed = playlist.songs.take(5).filterNot(::downloads)
        assertEquals("songs that failed", emptyList<Song>(), failed)
    }

    /** Like the player: from the start, read in full. */
    private fun downloads(song: Song): Boolean =
        try {
            val c = URI(YouTube.audioLink(song.address)).toURL().openConnection() as HttpURLConnection
            c.setRequestProperty("User-Agent", USER_AGENT)
            c.setRequestProperty("Range", "bytes=0-")
            val started = System.currentTimeMillis()
            val read = c.inputStream.use { it.readBytes().size.toLong() }
            println("${song.title}: ${c.responseCode}, $read of ${c.contentLengthLong} bytes in ${System.currentTimeMillis() - started} ms")
            read == c.contentLengthLong
        } catch (e: java.io.IOException) {
            println("${song.title}: ${e.message}")
            false
        }
}
