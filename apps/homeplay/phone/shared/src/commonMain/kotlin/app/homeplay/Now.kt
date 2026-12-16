// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

/** The phone's songs as a queue's address; a web playlist's is its link. */
const val PHONE = "phone"

/** What the player is doing, for the screens. [queue] is the address of what it plays, [index] the song's place in it. */
data class Now(
    val queue: String?,
    val queueName: String,
    val index: Int,
    val song: Song,
    val playing: Boolean,
    val failed: Boolean,
    val shuffle: Boolean,
    val repeat: Repeat,
)

/** How far into the song it is. The length is 0 until it is known. */
data class Progress(val positionMs: Long = 0, val lengthMs: Long = 0)

/** Off, the whole queue over again, or the one song. */
enum class Repeat { OFF, ALL, ONE }

fun nextRepeat(mode: Repeat) =
    when (mode) {
        Repeat.OFF -> Repeat.ALL
        Repeat.ALL -> Repeat.ONE
        Repeat.ONE -> Repeat.OFF
    }

/** What the full player offers for the song: its radio, or that it is starting. */
enum class RadioState { RADIO, STARTING }

/** Any web song's radio, in a radio too; nothing for a song with none (the phone's), nor for the song whose radio plays. */
fun radioState(now: Now, starting: Boolean): RadioState? =
    when {
        WebSources.radioLink(now.song.address).let { it == null || it == now.queue } -> null
        starting -> RadioState.STARTING
        else -> RadioState.RADIO
    }

/** What can be kept in Playlists: a web playlist or a Mix; not the phone's songs, the liked ones, or one song found. */
fun saveable(link: String?) = link != null && (WebSources.playlistLink(link) != null || WebSources.endless(link))
