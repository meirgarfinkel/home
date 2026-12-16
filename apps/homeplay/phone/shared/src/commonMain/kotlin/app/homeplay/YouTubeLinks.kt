// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

/** What HomePlay knows of YouTube's and YouTube Music's addresses, the same on every phone. */
object YouTubeLinks {
    private val LIST = Regex("""https?://(?:music\.|www\.|m\.)?youtube\.com/\S*[?&]list=([A-Za-z0-9_-]+)""")
    private val VIDEO = Regex("""https?://(?:(?:[a-z]+\.)?youtube\.com/watch\?(?:\S*&)?v=|youtu\.be/)([A-Za-z0-9_-]{11})\b.*""")
    private val ADDRESS = Regex("""https?://(?:[a-z]+\.)?(?:youtube\.com|youtu\.be)/.*""")
    private val VIDEO_COVER = Regex("""(https://i\.ytimg\.com/vi/[A-Za-z0-9_-]+/).*""")
    private val MUSIC_COVER = Regex("""(https://[a-z0-9]+\.googleusercontent\.com/[^=]+)=w\d+-h\d+(.*)""")

    /** Whether a song's or a playlist's address is YouTube's. */
    fun has(address: String) = ADDRESS.matches(address)

    /** The playlist's address in its one standard form, or null if the text holds none (one's own mix can't be read). */
    fun playlistLink(text: String): String? {
        val id = LIST.find(text)?.groupValues?.get(1) ?: return null
        if (id.startsWith("RDMM")) return null
        return "https://music.youtube.com/playlist?list=$id"
    }

    fun listId(link: String) = LIST.find(link)?.groupValues?.get(1)

    /** Mixes never end; RDCLAK ones are ordinary YouTube Music playlists. */
    fun endless(link: String) = listId(link)?.let { it.startsWith("RD") && !it.startsWith("RDCLAK") } == true

    fun videoId(songAddress: String) = VIDEO.matchEntire(songAddress)?.groupValues?.get(1)

    fun songAddress(videoId: String) = "https://music.youtube.com/watch?v=$videoId"

    /** The song's YouTube Music radio. */
    fun radioLink(songAddress: String) = videoId(songAddress)?.let { "https://music.youtube.com/playlist?list=RDAMVM$it" }

    /** Lists give small covers; where a larger one may be, or null if the cover isn't YouTube's. */
    fun largeCover(cover: String): String? {
        MUSIC_COVER.matchEntire(cover)?.let { return "${it.groupValues[1]}=w1080-h1080${it.groupValues[2]}" }
        return VIDEO_COVER.matchEntire(cover)?.let { "${it.groupValues[1]}maxresdefault.jpg" }
    }
}
