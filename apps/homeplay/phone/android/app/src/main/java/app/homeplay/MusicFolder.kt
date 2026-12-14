// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import java.util.TreeMap

/** The phone's own storage, as Android names it; any other is a card or a drive. */
private const val PHONE_STORAGE = "external_primary"
private const val CARD = "SD card"

/**
 * A folder with music in it, or in folders [inside] it. [path] is as in [Song.folder], [where] the folders it is in, for
 * telling two of the same name apart, and [songs] how many there are, with those inside.
 */
data class MusicFolder(val path: String, val name: String, val where: String, val songs: Int, val inside: List<MusicFolder>)

/** The folders the [songs] are in. One that only leads to another is left out, unless it is [chosen]. */
fun musicFolders(songs: List<Song>, chosen: Set<String> = emptySet()): List<MusicFolder> {
    class Node(val path: String, val name: String, val where: String) {
        var own = 0
        val inside = TreeMap<String, Node>(String.CASE_INSENSITIVE_ORDER.then(naturalOrder()))

        fun folders(): List<MusicFolder> = inside.values.map { it.folder() }

        fun folder(): MusicFolder {
            val only = inside.values.singleOrNull()
            if (own == 0 && only != null && path !in chosen) return only.folder()
            val below = folders()
            return MusicFolder(path, name, where, own + below.sumOf { it.songs }, below)
        }
    }

    val storages = TreeMap<String, Node>()
    for (song in songs) {
        val storage = song.folder.substringBefore(':')
        if (storage.isEmpty()) continue
        val start = if (storage == PHONE_STORAGE) "" else CARD
        var node = storages.getOrPut(storage) { Node("$storage:", start, "") }
        for (part in song.folder.substringAfter(':').split('/').filter { it.isNotEmpty() }) {
            val parent = node
            val where = if (parent.where.isEmpty()) parent.name else "${parent.where}/${parent.name}"
            node = parent.inside.getOrPut(part) { Node("${parent.path}$part/", part, where) }
        }
        node.own++
    }
    // Songs loose on a card are in the card itself; the phone's own storage isn't a folder anyone would know
    return storages.flatMap { (storage, node) -> if (storage != PHONE_STORAGE && node.own > 0) listOf(node.folder()) else node.folders() }
}

/** The songs of the [chosen] folders and the folders inside them; all of them when none is chosen. */
fun inFolders(songs: List<Song>, chosen: Set<String>) =
    if (chosen.isEmpty()) songs else songs.filter { song -> chosen.any { song.folder.startsWith(it) } }

/** [chosen] with [folder] chosen too, or no longer. A folder stands for those inside it; folders that are gone are dropped. */
fun toggled(chosen: Set<String>, folder: String, folders: List<MusicFolder>): Set<String> {
    fun paths(of: List<MusicFolder>): List<String> = of.flatMap { listOf(it.path) + paths(it.inside) }
    val kept = chosen intersect paths(folders).toSet()
    return if (folder in kept) kept - folder else kept.filterNot { it.startsWith(folder) }.toSet() + folder
}
