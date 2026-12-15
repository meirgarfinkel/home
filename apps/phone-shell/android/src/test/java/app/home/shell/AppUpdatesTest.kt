// SPDX-License-Identifier: AGPL-3.0-or-later
package app.home.shell

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AppUpdatesTest {
    private fun release(tag: String, apk: String? = "App.apk", body: String = "", prerelease: Boolean = false) =
        """{"tag_name":"$tag","draft":false,"prerelease":$prerelease,"body":"$body",
           "assets":[${apk?.let { """{"name":"$it","browser_download_url":"https://example.com/$tag/$it"}""" } ?: ""}]}"""

    private fun list(vararg r: String) = "[" + r.joinToString(",") + "]"

    private val sum = "a".repeat(64)

    @Test fun theNewestNewerReleaseOfThisAppIsOffered() {
        val releases = list(
            release("homeplay-android-0.2", body = "Notes.\\n\\nSHA-256: $sum"),
            release("homeplay-android-0.10"),
            release("homeplay-android-0.1"),
            release("homepix-android-0.9"),
            release("homeplay-0.5.0"),
        )
        val offer = AppUpdates.newest(releases, "homeplay-android", "0.1")!!
        assertEquals("0.10", offer.version)
        assertEquals("https://example.com/homeplay-android-0.10/App.apk", offer.apk)
        assertNull(offer.sha256)
        assertEquals(sum, AppUpdates.newest(list(release("homeplay-android-0.2", body = "SHA-256: $sum")), "homeplay-android", "0.1")!!.sha256)
    }

    @Test fun nothingWhenThisIsTheNewest() {
        assertNull(AppUpdates.newest(list(release("homeview-android-0.1")), "homeview-android", "0.1"))
        assertNull(AppUpdates.newest(list(release("homeview-android-0.1")), "homeview-android", "0.2"))
    }

    @Test fun preReleasesAndReleasesWithoutAnApkAreSkipped() {
        val releases = list(release("homepix-android-0.9", prerelease = true), release("homepix-android-0.8", apk = null), release("homepix-android-0.6"))
        assertEquals("0.6", AppUpdates.newest(releases, "homepix-android", "0.5")!!.version)
    }

    @Test fun aVersionThatIsntNumbersChecksNothing() {
        assertNull(AppUpdates.newest(list(release("homepix-android-0.9")), "homepix-android", "0.5-debug"))
    }
}
