// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import kotlinx.coroutines.runBlocking
import java.net.HttpURLConnection
import java.net.URI

/** Against the real YouTube Music: run with ./gradlew test -Plive, only where YouTube may be reached. */
class YouTubeLiveTest {
    @Before fun onlyWhenAsked() = assumeTrue(System.getProperty("live").toBoolean())

    @Test fun `a song search finds songs that play`() = runBlocking {
        val found = YouTube.search("moonlight sonata")
        println("found ${found.size}: ${found.take(5).map { "${it.title} / ${it.artist}" }}")
        assertTrue(found.size > 3)
        assertEquals("songs that failed", emptyList<Song>(), found.take(2).filterNot(::downloads))
    }

    @Test fun `a song's radio reads a first page and goes on`() = runBlocking {
        val song = YouTube.search("classical piano").first()
        val link = YouTube.radioLink(song.address)!!
        val first = YouTube.playlist(link).songs
        val more = newSongs(first, YouTube.more(link, first.last()))
        println("${YouTube.playlistName(link)}: ${first.size} songs, then ${more.size} more")
        assertTrue(first.size >= 10)
        assertTrue(more.isNotEmpty())
    }

    /** Like the player: from the start, with the stream's headers, the first megabyte. */
    private fun downloads(song: Song): Boolean =
        try {
            val audio = runBlocking { YouTube.audio(song.address) }
            val c = URI(audio.url).toURL().openConnection() as HttpURLConnection
            audio.headers.forEach { (name, value) -> c.setRequestProperty(name, value) }
            c.setRequestProperty("Range", "bytes=0-1048575")
            val read = c.inputStream.use { it.readBytes().size }
            println("${song.title}: ${c.responseCode}, $read bytes")
            read > 100_000
        } catch (e: Exception) {
            println("${song.title}: ${e.message}")
            false
        }
}
