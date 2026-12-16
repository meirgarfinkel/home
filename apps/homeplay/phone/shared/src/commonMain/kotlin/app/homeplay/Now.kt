// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

/** The phone's songs as a queue's address; a web playlist's is its link. */
const val PHONE = "phone"

/**
 * What the player is doing, for the screens. [queue] is the address of what it plays, [index] the song's place in it;
 * [problem], why the last song failed, in the player's or the web's own words (shown when it [failed]).
 */
data class Now(
    val queue: String?,
    val queueName: String,
    val index: Int,
    val song: Song,
    val playing: Boolean,
    val failed: Boolean,
    val shuffle: Boolean,
    val repeat: Repeat,
    val problem: String? = null,
)

/** How far into the song it is. The length is 0 until it is known. */
data class Progress(val positionMs: Long = 0, val lengthMs: Long = 0)

/**
 * How far into the song it is, from the player's [positionMs] and [playerLengthMs]. The song's own length, as its
 * platform gives it, wins when known: the iPhone's player can read a web song's audio file as twice as long as it is.
 */
fun heard(positionMs: Long, playerLengthMs: Long, knownLengthMs: Long?): Progress {
    val length = knownLengthMs?.takeIf { it > 0 } ?: playerLengthMs
    return Progress(if (length > 0) positionMs.coerceAtMost(length) else positionMs, length)
}

/** Played past the song's own length (whole seconds, so a second after it): its sound is over. */
fun pastEnd(positionMs: Long, knownLengthMs: Long?) =
    knownLengthMs != null && knownLengthMs > 0 && positionMs >= knownLengthMs + 1000

/** The iPhone player's failure in a line: the web's answer (`HTTP 403`) or the player's code, and what it said. */
fun playerProblem(error: String?, status: Long?, comment: String?): String =
    listOfNotNull(
        status?.takeIf { it != 0L }?.let { if (it > 0) "HTTP $it" else "error $it" },
        comment?.takeIf { it.isNotBlank() },
        error?.takeIf { it.isNotBlank() },
    ).distinct().joinToString(": ").ifEmpty { "the player gave no reason" }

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
