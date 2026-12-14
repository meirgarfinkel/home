// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.media3.common.MediaItem
import androidx.media3.exoplayer.ExoPlayer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

/** With the real player: wherever shuffle starts, every song gets its turn. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class ShuffleTest {
    private lateinit var player: ExoPlayer
    private val songs = List(20) { MediaItem.fromUri("https://example.com/$it") }

    @Before fun setUp() {
        player = ExoPlayer.Builder(RuntimeEnvironment.getApplication()).build()
        player.addListener(ShuffleFromCurrent(player))
    }

    @After fun tearDown() = player.release()

    private fun playedToTheEnd(): List<Int> {
        val played = mutableListOf(player.currentMediaItemIndex)
        while (player.hasNextMediaItem()) {
            player.seekToNextMediaItem()
            played += player.currentMediaItemIndex
        }
        return played
    }

    private fun assertAllPlayedFrom(first: Int) {
        val played = playedToTheEnd()
        assertEquals(first, played.first())
        assertEquals(songs.indices.toList(), played.sorted())
    }

    @Test fun `switched on during a song`() {
        player.setMediaItems(songs, 7, 0)
        player.shuffleModeEnabled = true
        assertAllPlayedFrom(7)
    }

    @Test fun `a new playlist with shuffle already on`() {
        player.shuffleModeEnabled = true
        player.setMediaItems(songs, 12, 0)
        assertAllPlayedFrom(12)
    }

    @Test fun `a song picked from the list`() {
        player.setMediaItems(songs, 0, 0)
        player.shuffleModeEnabled = true
        repeat(3) { player.seekToNextMediaItem() }
        val neighbours = setOf(player.currentMediaItemIndex, player.nextMediaItemIndex, player.previousMediaItemIndex)
        val picked = songs.indices.first { it !in neighbours }
        player.seekTo(picked, 0)
        assertAllPlayedFrom(picked)
    }

    @Test fun `switched off, the order is the playlist's again`() {
        player.setMediaItems(songs, 17, 0)
        player.shuffleModeEnabled = true
        player.shuffleModeEnabled = false
        assertEquals(listOf(17, 18, 19), playedToTheEnd())
    }
}
