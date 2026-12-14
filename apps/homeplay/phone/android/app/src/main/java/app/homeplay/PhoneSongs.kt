// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.content.ContentResolver
import android.content.ContentUris
import android.provider.MediaStore.Audio.Media

/** The music on the phone, as the phone's own list of its files has it (not ringtones, recordings and the like). */
fun phoneSongs(resolver: ContentResolver): List<Song> {
    val columns = arrayOf(Media._ID, Media.TITLE, Media.ARTIST, Media.ALBUM, Media.TRACK, Media.VOLUME_NAME, Media.RELATIVE_PATH)
    val rows = resolver.query(Media.EXTERNAL_CONTENT_URI, columns, "${Media.IS_MUSIC} != 0", null, null) ?: return emptyList()
    return rows.use {
        buildList {
            while (it.moveToNext()) {
                val address = ContentUris.withAppendedId(Media.EXTERNAL_CONTENT_URI, it.getLong(0)).toString()
                val path = it.getString(6).orEmpty().trim('/')
                val folder = "${it.getString(5).orEmpty()}:" + if (path.isEmpty()) "" else "$path/"
                add(Song(address, known(it.getString(1)), known(it.getString(2)), known(it.getString(3)), it.getInt(4), "$address/albumart", folder))
            }
        }
    }
}

private fun known(text: String?) = text?.takeIf { it != "<unknown>" }.orEmpty()
