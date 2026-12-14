// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.content.ContentProvider
import android.content.ContentValues
import android.database.Cursor
import android.database.MatrixCursor
import android.net.Uri
import android.provider.MediaStore
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowContentResolver

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class PhoneSongsTest {
    private var asked = ""

    /** The phone's own list of its music, with one complete song and one that says nothing about itself. */
    private inner class Media : ContentProvider() {
        override fun onCreate() = true

        override fun query(uri: Uri, columns: Array<String>?, where: String?, args: Array<String>?, order: String?): Cursor {
            asked = where.orEmpty()
            val rows =
                listOf(
                    mapOf("_id" to 7L, "title" to "First", "artist" to "Ann Lee", "album" to "One", "track" to 3, "volume_name" to "external_primary", "relative_path" to "Music/Rock/"),
                    mapOf("_id" to 8L, "title" to "recording 2", "artist" to "<unknown>", "album" to null, "track" to null, "volume_name" to "12ab-34cd", "relative_path" to "/"),
                )
            return MatrixCursor(columns!!).apply { rows.forEach { row -> addRow(columns.map { row[it] }) } }
        }

        override fun getType(uri: Uri) = null

        override fun insert(uri: Uri, values: ContentValues?) = null

        override fun delete(uri: Uri, where: String?, args: Array<String>?) = 0

        override fun update(uri: Uri, values: ContentValues?, where: String?, args: Array<String>?) = 0
    }

    @Test fun `the phone's music is read, with unknown details left empty`() {
        val media = Media()
        ShadowContentResolver.registerProviderInternal(MediaStore.AUTHORITY, media)
        val songs = phoneSongs(RuntimeEnvironment.getApplication().contentResolver)
        assertTrue(asked, asked.contains("is_music"))
        assertEquals(listOf("First", "recording 2"), songs.map { it.title })
        assertEquals(listOf("Ann Lee", ""), songs.map { it.artist })
        assertEquals(listOf("One", ""), songs.map { it.album })
        assertEquals(listOf("external_primary:Music/Rock/", "12ab-34cd:"), songs.map { it.folder })
        assertEquals("content://media/external/audio/media/7", songs[0].address)
        assertEquals("content://media/external/audio/media/7/albumart", songs[0].cover)
    }
}
