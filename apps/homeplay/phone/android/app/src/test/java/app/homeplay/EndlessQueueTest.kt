// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.os.Looper
import androidx.media3.common.MediaMetadata
import androidx.media3.exoplayer.ExoPlayer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.io.IOException
import java.util.concurrent.Executor

/** With the real player: a queue that never ends is topped up near its end, by the service, screen or no screen. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class EndlessQueueTest {
    private val mix = "https://music.youtube.com/playlist?list=RDAMVMaaaaaaaaaa0"
    private lateinit var player: ExoPlayer
    private val asked = mutableListOf<String>()
    private var answer: (Song) -> List<Song> = { emptyList() }
    private val now = Executor { it.run() }

    private fun song(n: Int) = Song("https://www.youtube.com/watch?v=aaaaaaaa%03d".format(n), "Song $n", "Ann Lee")

    @Before fun setUp() {
        player = ExoPlayer.Builder(RuntimeEnvironment.getApplication()).build()
        player.addListener(ShuffleFromCurrent(player))
        player.addListener(EndlessQueue(player, { _, after -> asked += after.title; answer(after) }, now, now))
    }

    @After fun tearDown() = player.release()

    private fun queue(link: String, songs: List<Song>, at: Int) {
        player.setMediaItems(songs.map { playable(itemOf(it)) }, at, 0)
        player.playlistMetadata = MediaMetadata.Builder().setTitle("A radio").setDescription(link).build()
        idle()
    }

    /** The player tells its listeners through the main thread. */
    private fun idle() = shadowOf(Looper.getMainLooper()).idle()

    private fun next() {
        player.seekToNextMediaItem()
        idle()
    }

    private fun held() = List(player.mediaItemCount) { songOf(player.getMediaItemAt(it)).title }

    @Test fun `wants more with five songs or fewer left`() {
        assertTrue(wantsMore(5))
        assertFalse(wantsMore(6))
        assertTrue(wantsMore(0))
    }

    @Test fun `an endless queue is topped up near its end`() {
        answer = { listOf(song(5), song(6), song(7)) }
        queue(mix, List(6) { song(it) }, 1)
        assertEquals(List(8) { "Song $it" }, held())
        assertEquals("Song 5", asked.first())
    }

    @Test fun `a reading with nothing new ends it`() {
        answer = { listOf(song(1)) }
        queue(mix, List(6) { song(it) }, 1)
        next()
        assertEquals(listOf("Song 5"), asked)
    }

    @Test fun `an ordinary playlist is never topped up`() {
        queue("https://music.youtube.com/playlist?list=PLabc_-123", List(3) { song(it) }, 0)
        next()
        assertEquals(emptyList<String>(), asked)
    }

    @Test fun `a failed reading is tried again at the next song`() {
        var fail = true
        answer = { if (fail) { fail = false; throw IOException("offline") } else listOf(song(9)) }
        queue(mix, List(6) { song(it) }, 1)
        assertEquals(6, player.mediaItemCount)
        next()
        assertEquals("Song 9", held().last())
    }

    @Test fun `with shuffle on, what is left counts in the shuffled order`() {
        answer = { listOf(song(50)) }
        player.shuffleModeEnabled = true
        queue(mix, List(20) { song(it) }, 0)
        repeat(13) { next() }
        assertTrue(asked.isEmpty())
        next() // 5 left in the shuffled order
        assertEquals(1, asked.size)
    }

    @Test fun `a top-up wanders from another artist's song and is spread`() {
        val queued = listOf(song(0), song(1), song(2)).map { it.copy(artist = "Ann Lee") } + song(3).copy(artist = "Sam Porter")
        val read = listOf(song(10).copy(artist = "Ann Lee"), song(11).copy(artist = "Kim Day"), song(12).copy(artist = "Ann Lee"))
        answer = { if (asked.size == 1) read else emptyList() } // one reading, then the end
        queue(mix, queued, 0)
        assertEquals("Song 3", asked.first())
        assertEquals(listOf("Song 0", "Song 1", "Song 2", "Song 3", "Song 11"), held()) // Ann Lee had 3 of the last 6
    }

    @Test fun `a song skipped before its end isn't wandered from`() {
        // Songs 1 to 3 are the only ones by other artists than the first song's, and all three are skipped
        val queued = List(10) { song(it).copy(artist = if (it in 1..3) "Artist $it" else "Ann Lee") }
        queue(mix, queued, 0)
        repeat(4) { next() } // at song 4, five left: it reads
        assertEquals(listOf("Song 9"), asked) // none left by another artist: the latest not skipped
    }
}
