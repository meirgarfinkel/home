// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homepix

import org.json.JSONArray
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PhotosTest {
    @Test fun thePlaceIsUnderDcim() {
        assertEquals("Camera/IMG_1.jpg", placeOf("external_primary", "DCIM/Camera/", "IMG_1.jpg"))
        assertEquals("Camera/IMG_1.jpg", placeOf(null, "DCIM/Camera/", "IMG_1.jpg"))
        assertEquals("IMG_2.jpg", placeOf("external_primary", "DCIM/", "IMG_2.jpg"))
    }

    @Test fun anSdCardsFilesHaveAPlaceOfTheirOwn() =
        assertEquals("SD 1A2B-3C4D/Camera/IMG_1.jpg", placeOf("1a2b-3c4d", "DCIM/Camera/", "IMG_1.jpg"))

    @Test fun hiddenFilesAndFoldersAreLeftOut() {
        assertTrue(hidden("Camera/.thumbnails/x.jpg"))
        assertTrue(hidden(".trashed-1714557600-IMG_1.jpg"))
        assertTrue(hidden("Camera//IMG_1.jpg"))
        assertFalse(hidden("Camera/IMG_1.jpg"))
    }

    @Test fun theListIsWhatTheCoreReads() {
        val got = JSONArray(listJson(listOf(Local("content://media/external/file/7", "Camera/IMG_1.jpg", 1000, 1714557600))))
        assertEquals(1, got.length())
        val f = got.getJSONObject(0)
        assertEquals("content://media/external/file/7", f.getString("key"))
        assertEquals("Camera/IMG_1.jpg", f.getString("path"))
        assertEquals(1000L, f.getLong("size"))
        assertEquals(1714557600L, f.getLong("time"))
    }
}

class PermissionsTest {
    private val images = "android.permission.READ_MEDIA_IMAGES"
    private val videos = "android.permission.READ_MEDIA_VIDEO"
    private val selected = "android.permission.READ_MEDIA_VISUAL_USER_SELECTED"

    @Test fun android14AsksForSelectedPhotosToo() {
        assertTrue(selected in photoPermissions(34))
        assertFalse(selected in photoPermissions(33))
    }

    @Test fun selectedPhotosAreEnoughToSend() {
        assertTrue(canRead(34) { it == selected })
        assertTrue(canRead(34) { it == images || it == videos })
        assertFalse(canRead(34) { false })
        assertTrue(canRead(31) { it == "android.permission.READ_EXTERNAL_STORAGE" })
    }
}
