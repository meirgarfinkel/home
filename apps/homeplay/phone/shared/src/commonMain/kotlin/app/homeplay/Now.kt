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

/** What the full player offers for the song: a radio, or saving the radio (a playlist that never ends) playing. */
enum class RadioState { RADIO, STARTING, SAVE, SAVING, SAVED }

/** Nothing for a song with no radio, as the phone's songs. */
fun radioState(now: Now, saved: List<SavedPlaylist>, starting: Boolean, saving: Boolean): RadioState? =
    when {
        WebSources.endless(now.queue) ->
            when {
                saved.any { it.link == now.queue } -> RadioState.SAVED
                saving -> RadioState.SAVING
                else -> RadioState.SAVE
            }
        WebSources.radioLink(now.song.address) == null -> null
        starting -> RadioState.STARTING
        else -> RadioState.RADIO
    }
