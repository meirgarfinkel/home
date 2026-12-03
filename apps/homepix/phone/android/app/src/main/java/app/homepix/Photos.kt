// SPDX-License-Identifier: AGPL-3.0-or-later
// The phone's photos and videos for sending: everything in DCIM the gallery lists and has finished writing. Only
// read, never changed.
package app.homepix

import android.content.ContentUris
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.net.toUri
import android.os.Build
import android.provider.MediaStore
import app.homepix.homepixcore.Files
import org.json.JSONArray
import org.json.JSONObject
import java.io.FileInputStream
import java.nio.ByteBuffer

/** A file for the core: its key (a content URI), its place under DCIM, size and time (seconds). */
data class Local(val key: String, val path: String, val size: Long, val time: Long)

/** Where a file goes in the phone's import: its folders under DCIM; an SD card's under "SD <its id>/". */
fun placeOf(volume: String?, relativePath: String, name: String): String {
    val rel = relativePath.removePrefix("DCIM/") + name
    return if (volume == null || volume == "external_primary" || volume == "external") rel else "SD ${volume.uppercase()}/$rel"
}

/** Hidden (a dot file or folder, the gallery's trash) or not a proper place: left out. */
fun hidden(place: String): Boolean = place.split('/').any { it.isEmpty() || it.startsWith(".") }

fun listJson(files: List<Local>): String = JSONArray().apply {
    files.forEach { put(JSONObject().put("key", it.key).put("path", it.path).put("size", it.size).put("time", it.time)) }
}.toString()

/** The permissions sending needs: the photos and videos, and their places as taken (else Android removes the
 * location from what's read, and the library gets a copy without it). */
/// (Android 14 and later: "Select photos" grants READ_MEDIA_VISUAL_USER_SELECTED, which lasts in the background;
/// without asking for it, a partial choice is taken back as soon as the app leaves the screen.)
private const val IMAGES = "android.permission.READ_MEDIA_IMAGES"
private const val VIDEOS = "android.permission.READ_MEDIA_VIDEO"
private const val SELECTED = "android.permission.READ_MEDIA_VISUAL_USER_SELECTED"
private const val STORAGE = "android.permission.READ_EXTERNAL_STORAGE"
private const val LOCATION = "android.permission.ACCESS_MEDIA_LOCATION"

fun photoPermissions(sdk: Int = Build.VERSION.SDK_INT): Array<String> = when {
    sdk >= 34 -> arrayOf(IMAGES, VIDEOS, SELECTED, LOCATION)
    sdk >= 33 -> arrayOf(IMAGES, VIDEOS, LOCATION)
    else -> arrayOf(STORAGE, LOCATION)
}

/** Sending can read photos: all of them, or (Android 14+) the ones chosen. */
fun canRead(sdk: Int, granted: (String) -> Boolean): Boolean = when {
    sdk >= 34 -> (granted(IMAGES) && granted(VIDEOS)) || granted(SELECTED)
    sdk >= 33 -> granted(IMAGES) && granted(VIDEOS)
    else -> granted(STORAGE)
}

fun canReadPhotos(context: Context): Boolean =
    canRead(Build.VERSION.SDK_INT) { context.checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }

fun cameraFiles(context: Context): List<Local> {
    val out = ArrayList<Local>()
    val types = "${MediaStore.Files.FileColumns.MEDIA_TYPE_IMAGE},${MediaStore.Files.FileColumns.MEDIA_TYPE_VIDEO}"
    context.contentResolver.query(
        MediaStore.Files.getContentUri(MediaStore.VOLUME_EXTERNAL),
        arrayOf(
            MediaStore.MediaColumns._ID, MediaStore.MediaColumns.RELATIVE_PATH, MediaStore.MediaColumns.DISPLAY_NAME,
            MediaStore.MediaColumns.VOLUME_NAME, MediaStore.MediaColumns.SIZE, MediaStore.MediaColumns.DATE_MODIFIED,
        ),
        "${MediaStore.Files.FileColumns.MEDIA_TYPE} IN ($types) AND ${MediaStore.MediaColumns.RELATIVE_PATH} LIKE 'DCIM/%' " +
            "AND ${MediaStore.MediaColumns.IS_PENDING} = 0",
        null, null,
    )?.use { c ->
        while (c.moveToNext()) {
            val volume = c.getString(3) ?: MediaStore.VOLUME_EXTERNAL_PRIMARY
            val place = placeOf(volume, c.getString(1) ?: continue, c.getString(2) ?: continue)
            if (hidden(place)) continue
            val size = c.getLong(4)
            if (size <= 0) continue
            val uri = ContentUris.withAppendedId(MediaStore.Files.getContentUri(volume), c.getLong(0))
            out += Local(uri.toString(), place, size, c.getLong(5))
        }
    }
    return out
}

/** The core reads files through this: a piece of a content URI's bytes, the original (with its location) when
 * allowed. */
class ContentFiles(private val context: Context) : Files {
    private val original = context.checkSelfPermission("android.permission.ACCESS_MEDIA_LOCATION") == PackageManager.PERMISSION_GRANTED

    override fun read(key: String, offset: Long, size: Long): ByteArray {
        var uri = key.toUri()
        if (original) uri = MediaStore.setRequireOriginal(uri)
        context.contentResolver.openFileDescriptor(uri, "r")!!.use { fd ->
            FileInputStream(fd.fileDescriptor).channel.use { ch ->
                val buf = ByteBuffer.allocate(size.coerceAtMost(8L shl 20).toInt())
                var at = offset
                while (buf.hasRemaining()) {
                    val n = ch.read(buf, at)
                    if (n <= 0) break
                    at += n
                }
                return buf.array().copyOf(buf.position())
            }
        }
    }
}
