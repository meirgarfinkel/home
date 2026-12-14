// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.media3.common.Player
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
import org.robolectric.annotation.Config

/** With the real player: what is in its queue, and what comes next. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class QueueTest {
    private lateinit var player: ExoPlayer
    private val songs = List(6) { Song("https://example.com/$it", "Song $it", "Ann Lee", "One", cover = "https://example.com/$it.jpg") }

    @Before fun setUp() {
        player = ExoPlayer.Builder(RuntimeEnvironment.getApplication()).build()
        player.addListener(ShuffleFromCurrent(player))
        player.setMediaItems(songs.map { playable(itemOf(it)) }, 3, 0)
    }

    @After fun tearDown() = player.release()

    private fun next() = upNext(player.currentTimeline, player.currentMediaItemIndex, player.repeatMode, player.shuffleModeEnabled)

    @Test fun `a song comes back from the player as it went in`() =
        assertEquals(songs, List(player.mediaItemCount) { songOf(player.getMediaItemAt(it)) })

    @Test fun `the queue is recognized only with the same songs in the same order`() {
        assertTrue(player.holds(songs))
        assertFalse(player.holds(songs.reversed()))
        assertFalse(player.holds(songs.drop(1)))
    }

    @Test fun `what comes next`() {
        assertEquals(listOf(4, 5), next())
        player.repeatMode = Player.REPEAT_MODE_ALL
        assertEquals(listOf(4, 5, 0, 1, 2), next())
        player.repeatMode = Player.REPEAT_MODE_ONE
        assertEquals(listOf(4, 5), next())
    }

    @Test fun `with shuffle, every other song comes next, with repeat too`() {
        player.shuffleModeEnabled = true
        assertEquals(listOf(0, 1, 2, 4, 5), next().sorted())
        player.repeatMode = Player.REPEAT_MODE_ALL
        assertEquals(listOf(0, 1, 2, 4, 5), next().sorted())
        player.seekToNextMediaItem()
        assertEquals(5, next().toSet().size)
    }

    @Test fun `an empty queue has nothing next`() {
        player.clearMediaItems()
        assertEquals(emptyList<Int>(), next())
    }

    @Test fun `repeat goes from off to all to one and off again`() {
        val modes = generateSequence(Player.REPEAT_MODE_OFF, ::nextRepeat).take(4).toList()
        assertEquals(listOf(Player.REPEAT_MODE_OFF, Player.REPEAT_MODE_ALL, Player.REPEAT_MODE_ONE, Player.REPEAT_MODE_OFF), modes)
    }
}
