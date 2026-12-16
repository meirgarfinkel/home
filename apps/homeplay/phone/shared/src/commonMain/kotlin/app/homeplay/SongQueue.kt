// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

/**
 * A queue of songs as the iPhone's player keeps it (Android's has its own, in Media3): the songs in their own order,
 * the order they play in (shuffled or not), where it is, and which songs were heard to their end or left early, for
 * the radio's wandering ([wanderFrom]).
 */
class SongQueue {
    /** The address of what it plays: a playlist's link, [PHONE], or a song's own address. */
    var link: String? = null
        private set
    var name = ""
        private set
    var songs: List<Song> = emptyList()
        private set
    var repeat = Repeat.OFF
    var shuffled = false
        private set

    private var order: List<Int> = emptyList()
    private var at = 0

    val heard = mutableListOf<Song>()
    val skipped = mutableSetOf<String>()

    /** The playing song's place in [songs]. */
    val index get() = order.getOrNull(at) ?: -1

    fun current(): Song? = songs.getOrNull(index)

    fun play(link: String, name: String, songs: List<Song>, index: Int) {
        this.link = link
        this.name = name
        this.songs = songs
        heard.clear()
        skipped.clear()
        order = arrange(index)
        at = order.indexOf(index).coerceAtLeast(0)
    }

    /** The songs in their own order; shuffled, [first] and then the rest at random. */
    private fun arrange(first: Int): List<Int> {
        if (!shuffled || first !in songs.indices) return songs.indices.toList()
        return listOf(first) + songs.indices.filter { it != first }.shuffled()
    }

    /**
     * To the next song: [auto] when the song played to its end (it was heard), not when the listener moved on (it was
     * skipped). False at the end of a queue that doesn't repeat.
     */
    fun advance(auto: Boolean): Boolean {
        val song = current() ?: return false
        if (auto) heard += song else skipped += song.address
        if (auto && repeat == Repeat.ONE) return true
        return when {
            at + 1 < order.size -> {
                at++
                true
            }
            repeat == Repeat.ALL || (repeat == Repeat.ONE && !auto) -> {
                at = 0
                true
            }
            else -> false
        }
    }

    fun previous() {
        if (at > 0) at-- else if (repeat == Repeat.ALL) at = order.lastIndex
    }

    /** Plays the song at [index] in [songs]; the one playing was left early. */
    fun jump(index: Int) {
        if (index !in songs.indices) return
        current()?.let { if (it != songs[index]) skipped += it.address }
        at = order.indexOf(index)
    }

    fun shuffle(on: Boolean) {
        if (on == shuffled) return
        shuffled = on
        val now = index
        if (now < 0) return
        order = arrange(now)
        at = order.indexOf(now)
    }

    fun add(more: List<Song>) {
        val from = songs.size
        songs = songs + more
        order = order + (from until songs.size)
    }

    /** The radio plays after the song playing, which goes on: the rest of the queue is replaced. */
    fun startRadio(radio: Radio) {
        val song = current() ?: return
        link = radio.link
        name = radio.name
        heard.clear()
        skipped.clear()
        songs = nextSongs(listOf(song), radio.songs).let { listOf(song) + it }
        order = arrange(0)
        at = 0
    }

    /** The songs to come, with their places in [songs], at most [most]. Repeating one song doesn't change what Next plays. */
    fun upNext(most: Int = 100): List<Pair<Int, Song>> {
        if (order.isEmpty()) return emptyList()
        val after = order.drop(at + 1) + if (repeat == Repeat.ALL) order.take(at) else emptyList()
        return after.take(most).map { it to songs[it] }
    }

    /** How many songs are left before the end, counting no further than six. */
    fun left() = (order.size - at - 1).coerceAtMost(6)
}
