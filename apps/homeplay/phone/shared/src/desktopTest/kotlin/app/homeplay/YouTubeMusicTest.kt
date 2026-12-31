// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import com.metrolist.innertubex.pages.AlbumRef
import com.metrolist.innertubex.pages.ArtistRef
import com.metrolist.innertubex.models.YouTubeLocale
import com.metrolist.innertubex.pages.SongItem
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** What HomePlay makes of YouTube Music's links and songs, without the network. */
class YouTubeMusicTest {
    @Test fun `playlist links are recognized in every usual form`() {
        val standard = "https://music.youtube.com/playlist?list=PLabc_-123"
        listOf(
            standard,
            " https://music.youtube.com/playlist?list=PLabc_-123&si=XYZ ",
            "https://www.youtube.com/playlist?list=PLabc_-123",
            "https://music.youtube.com/watch?v=vmS8X64bkZM&list=PLabc_-123",
            "My mix https://youtube.com/playlist?si=XYZ&list=PLabc_-123",
        ).forEach { assertEquals(it, standard, YouTubeLinks.playlistLink(it)) }
    }

    @Test fun `anything else is refused, one's own mix too`() {
        listOf("", "PLabc", "https://music.youtube.com/watch?v=vmS8X64bkZM", "https://example.com/playlist?list=PLabc",
            "https://music.youtube.com/playlist?list=RDMMabcdefghijk")
            .forEach { assertNull(it, YouTubeLinks.playlistLink(it)) }
    }

    @Test fun `a song's radio is its YouTube Music Mix, and only Mixes are endless`() {
        val radio = "https://music.youtube.com/playlist?list=RDAMVMvmS8X64bkZM"
        listOf("https://www.youtube.com/watch?v=vmS8X64bkZM", "https://music.youtube.com/watch?v=vmS8X64bkZM&si=x", "https://youtu.be/vmS8X64bkZM")
            .forEach { assertEquals(it, radio, YouTubeLinks.radioLink(it)) }
        assertNull(YouTubeLinks.radioLink("content://media/external/audio/media/1"))
        assertTrue(YouTubeLinks.endless(radio))
        assertFalse(YouTubeLinks.endless("https://music.youtube.com/playlist?list=PLabc_-123"))
        assertFalse(YouTubeLinks.endless("https://music.youtube.com/playlist?list=RDCLAK5uy_x"))
    }

    @Test fun `a YouTube Music song becomes a HomePlay song`() {
        val item = SongItem("vmS8X64bkZM", "First song", "https://lh3.googleusercontent.com/abc=w60-h60-l90-rj",
            listOf(ArtistRef("Ann Lee", "UC1"), ArtistRef("Sam Porter", null)), AlbumRef("Mornings", "MPREb1"))
        assertEquals(
            Song("https://music.youtube.com/watch?v=vmS8X64bkZM", "First song", "Ann Lee, Sam Porter", "Mornings",
                cover = "https://lh3.googleusercontent.com/abc=w60-h60-l90-rj"),
            songOf(item),
        )
    }

    @Test fun `a larger cover is asked for where there may be one`() {
        assertEquals("https://lh3.googleusercontent.com/abc=w1080-h1080-l90-rj", YouTubeLinks.largeCover("https://lh3.googleusercontent.com/abc=w60-h60-l90-rj"))
        assertEquals("https://i.ytimg.com/vi/vmS8X64bkZM/maxresdefault.jpg", YouTubeLinks.largeCover("https://i.ytimg.com/vi/vmS8X64bkZM/hqdefault.jpg?sqp=a"))
        assertNull(YouTubeLinks.largeCover("content://media/external/audio/media/12/albumart"))
    }

    @Test fun `the phone's language goes to YouTube without its unit and calendar settings`() {
        assertEquals(YouTubeLocale("US", "en-US"), plainLocale(YouTubeLocale("US", "en-US-u-ms-metric-mu-celsius")))
        assertEquals(YouTubeLocale("IL", "he-IL"), plainLocale(YouTubeLocale("IL", "he-IL-u-ca-hebrew")))
        assertEquals(YouTubeLocale("TW", "zh-Hant-TW"), plainLocale(YouTubeLocale("TW", "zh-Hant-TW")))
        assertEquals(YouTubeLocale("US", "en"), plainLocale(YouTubeLocale("", "en-x-private")))
    }

    @Test fun `only audio a phone's player reads as one file is asked for, never YouTube's own streaming (SABR) or HLS`() {
        assertFalse(songAudio.allowSabr)
        assertFalse(songAudio.allowHls)
        assertFalse(songAudio.wantVideo)
        assertTrue(songAudio.allowBoundedRange)
    }
}
