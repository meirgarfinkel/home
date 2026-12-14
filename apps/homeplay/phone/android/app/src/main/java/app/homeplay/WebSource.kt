// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

/**
 * A platform on the web whose playlists can be played. A new one is a new object in [WebSources]: the screens, the saved
 * list and the player name none. The calls that use the network are never made from the main thread; they throw an
 * IOException when the platform can't be reached.
 */
interface WebSource {
    /** As the owner knows it, for messages. */
    val name: String

    /** Whether a song's or a playlist's address is this platform's. */
    fun has(address: String): Boolean

    /** The playlist's address in its one standard form, or null if the text holds no playlist link of this platform. */
    fun playlistLink(text: String): String?

    /** Uses the network. */
    fun playlistName(link: String): String

    /** All its songs. Uses the network. */
    fun playlist(link: String): Playlist

    /** A direct link to a song's audio, which may expire. Uses the network. */
    fun audioLink(songUrl: String): String

    /** Where a larger picture than this cover may be (there may be none), or null if the cover isn't this platform's. */
    fun largeCover(cover: String): String? = null

    /** The song's link didn't work: look it up again the next time. */
    fun forget(songUrl: String)
}

object WebSources {
    private val all = listOf<WebSource>(YouTube)

    fun of(address: String) = all.firstOrNull { it.has(address) }

    fun largeCover(cover: String) = all.firstNotNullOfOrNull { it.largeCover(cover) }

    fun playlistLink(text: String) = all.firstNotNullOfOrNull { it.playlistLink(text) }
}
