// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

/** What to do when a song fails: try it once more, then skip it; stop after 5 failed songs in a row. */
class FailureRule {
    enum class Action { RETRY, SKIP, STOP }

    private var retried: String? = null
    private var failedSongs = 0

    fun failed(song: String, hasNext: Boolean): Action {
        if (retried != song) {
            retried = song
            return Action.RETRY
        }
        failedSongs++
        if (failedSongs < MAX_FAILED_SONGS && hasNext) return Action.SKIP
        playing()
        return Action.STOP
    }

    fun playing() {
        retried = null
        failedSongs = 0
    }

    private companion object {
        const val MAX_FAILED_SONGS = 5
    }
}
