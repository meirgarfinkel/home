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

    /** A song's audio: a direct link, which may expire, and the headers to ask with. Uses the network. */
    fun audio(songUrl: String): Audio

    /** Where a larger picture than this cover may be (there may be none), or null if the cover isn't this platform's. */
    fun largeCover(cover: String): String? = null

    /** The song's link didn't work: look it up again the next time. */
    fun forget(songUrl: String)

    /** Songs found by the [words]. Uses the network. */
    fun search(words: String): List<Song> = emptyList()

    /** The link of a playlist of songs like this one (a radio), or null if the platform has none for it. */
    fun radioLink(songUrl: String): String? = null

    /** Whether the playlist never ends: [playlist] gives its first songs, [more] those that follow. */
    fun endless(link: String): Boolean = false

    /** The songs that follow [after] in an endless playlist; some may be ones already had. Uses the network. */
    fun more(link: String, after: Song): List<Song> = emptyList()
}

object WebSources {
    private val all = listOf<WebSource>(YouTube)

    fun of(address: String) = all.firstOrNull { it.has(address) }

    fun largeCover(cover: String) = all.firstNotNullOfOrNull { it.largeCover(cover) }

    fun playlistLink(text: String) = all.firstNotNullOfOrNull { it.playlistLink(text) }

    /** Uses the network. */
    fun search(words: String) = all.first().search(words)

    fun radioLink(songUrl: String) = of(songUrl)?.radioLink(songUrl)

    fun endless(link: String?) = link != null && of(link)?.endless(link) == true
}
