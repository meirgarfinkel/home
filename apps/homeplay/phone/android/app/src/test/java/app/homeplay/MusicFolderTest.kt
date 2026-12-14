// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import org.junit.Assert.assertEquals
import org.junit.Test

/** Choosing which of the phone's folders to play from. */
class MusicFolderTest {
    private fun song(folder: String) = Song(folder, "", "", folder = folder)

    private val songs =
        listOf(
            "external_primary:Music/", "external_primary:Music/Rock/", "external_primary:Music/Rock/", "external_primary:Music/Rock 2/",
            "external_primary:Chats/Media/Voice/", "external_primary:", "12ab-34cd:Albums/One/",
        ).map(::song)
    private val rock = "external_primary:Music/Rock/"
    private val music = "external_primary:Music/"

    private fun lines(of: List<MusicFolder>, depth: Int = 0): List<String> =
        of.flatMap { listOf("${"  ".repeat(depth)}${it.name} ${it.songs}" + if (depth == 0) " in '${it.where}'" else "") + lines(it.inside, depth + 1) }

    @Test fun `the folders with music, without those that only lead to one`() =
        assertEquals(
            listOf("One 1 in 'SD card/Albums'", "Voice 1 in 'Chats/Media'", "Music 4 in ''", "  Rock 2", "  Rock 2 1"),
            lines(musicFolders(songs)),
        )

    @Test fun `songs loose on a card are in the card`() =
        assertEquals(listOf("SD card 2 in ''", "  One 1"), lines(musicFolders(listOf(song("12ab-34cd:"), song("12ab-34cd:One/")))))

    @Test fun `a chosen folder stays listed when its own songs are gone`() {
        val left = listOf(song(rock))
        assertEquals(listOf("Rock 1 in 'Music'"), lines(musicFolders(left)))
        assertEquals(listOf("Music 1 in ''", "  Rock 1"), lines(musicFolders(left, setOf(music))))
    }

    @Test fun `a chosen folder brings those inside it, and not one whose name only starts the same`() {
        assertEquals(songs, inFolders(songs, emptySet()))
        assertEquals(4, inFolders(songs, setOf(music)).size)
        assertEquals(2, inFolders(songs, setOf(rock)).size)
        assertEquals(0, inFolders(songs, setOf("external_primary:Gone/")).size)
    }

    @Test fun `choosing and unchoosing`() {
        val folders = musicFolders(songs)
        assertEquals(setOf(rock), toggled(emptySet(), rock, folders))
        assertEquals("the one around it takes over", setOf(music), toggled(setOf(rock), music, folders))
        assertEquals(emptySet<String>(), toggled(setOf(music), music, folders))
        assertEquals("one that is gone is dropped", setOf(rock), toggled(setOf("external_primary:Gone/"), rock, folders))
    }
}
