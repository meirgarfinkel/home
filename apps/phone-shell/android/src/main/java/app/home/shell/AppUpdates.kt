// SPDX-License-Identifier: AGPL-3.0-or-later
package app.home.shell

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Build
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import org.json.JSONArray

/**
 * The phone app's own updates (ADR 0038), as the computer apps have theirs: the project's releases page is looked at
 * for a newer `<app>-android-<version>`, its APK is downloaded and checked against the SHA-256 its release gives, and
 * Android's own installer installs it. Android asks once to allow the app to install, and refuses an APK not signed
 * with the app's own key. Nothing installs itself: the person chooses. Check and install block: call them off the
 * main thread.
 */
class AppUpdates(context: Context, private val tag: String) {
    private val context = context.applicationContext

    /** The version this copy was built as (versionName). */
    val version: String =
        runCatching { this.context.packageManager.getPackageInfo(this.context.packageName, 0).versionName }.getOrNull() ?: ""

    /** A newer release: its version, its APK's address and the APK's SHA-256 (null when the release gives none). */
    data class Offer(val version: String, val apk: String, val sha256: String?)

    /** The newest release newer than this one, or null when this is the newest. */
    fun check(): Offer? {
        val body =
            try {
                read(RELEASES)
            } catch (e: IOException) {
                throw IOException("Couldn't reach the releases page. Is the phone online?", e)
            }
        return newest(body, tag, version)
    }

    /** Downloads [offer], checks it, and hands it to Android's installer, which asks the person to confirm. */
    fun install(offer: Offer) {
        val dir = File(context.cacheDir, "updates").apply { mkdirs() }
        dir.listFiles()?.forEach { it.delete() } // (only the newest is kept)
        val apk = File(dir, "$tag-${offer.version}.apk")
        try {
            open(offer.apk).inputStream.use { input -> apk.outputStream().use { input.copyTo(it) } }
        } catch (e: IOException) {
            apk.delete()
            throw IOException("The download stopped. Try again.", e)
        }
        if (offer.sha256 != null && sha256(apk) != offer.sha256) {
            apk.delete()
            throw IOException("The download didn't match its release. Try again.")
        }
        val installer = context.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
        params.setAppPackageName(context.packageName)
        val id = installer.createSession(params)
        installer.openSession(id).use { session ->
            apk.inputStream().use { input ->
                session.openWrite("app.apk", 0, apk.length()).use { out ->
                    input.copyTo(out)
                    session.fsync(out)
                }
            }
            val done = Intent(context, UpdateReceiver::class.java).setPackage(context.packageName)
            val flags = PendingIntent.FLAG_UPDATE_CURRENT or (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)
            session.commit(PendingIntent.getBroadcast(context, id, done, flags).intentSender)
        }
        apk.delete()
    }

    companion object {
        const val RELEASES = "https://api.github.com/repos/meirgarfinkel/home/releases?per_page=50"
        private val SHA = Regex("""SHA-256:\s*([0-9a-f]{64})""")

        /** What Android's installer said last, when it didn't install (shown once by whoever asked). */
        @Volatile var refused: String? = null

        /** The newest release named `<tag>-<version>` in [releases] (GitHub's JSON) newer than [current], with an APK. */
        fun newest(releases: String, tag: String, current: String): Offer? {
            val now = versionKey(current) ?: return null
            val pattern = Regex(Regex.escape(tag) + """-(\d+(?:\.\d+){0,3})""")
            val list = JSONArray(releases)
            var best: Pair<List<Int>, Offer>? = null
            for (i in 0 until list.length()) {
                val r = list.getJSONObject(i)
                if (r.optBoolean("draft") || r.optBoolean("prerelease")) continue
                val v = pattern.matchEntire(r.optString("tag_name"))?.groupValues?.get(1) ?: continue
                val key = versionKey(v) ?: continue
                if (compare(key, now) <= 0 || (best != null && compare(key, best.first) <= 0)) continue
                val assets = r.optJSONArray("assets") ?: continue
                val apk = (0 until assets.length()).map { assets.getJSONObject(it) }
                    .firstOrNull { it.optString("name").endsWith(".apk") }?.optString("browser_download_url") ?: continue
                best = key to Offer(v, apk, SHA.find(r.optString("body"))?.groupValues?.get(1))
            }
            return best?.second
        }

        fun versionKey(v: String): List<Int>? =
            if (Regex("""\d+(\.\d+){0,3}""").matches(v)) v.split('.').map { it.toInt() } else null

        private fun compare(a: List<Int>, b: List<Int>): Int {
            for (i in 0 until maxOf(a.size, b.size)) {
                val d = a.getOrElse(i) { 0 } - b.getOrElse(i) { 0 }
                if (d != 0) return d
            }
            return 0
        }

        private fun open(url: String): HttpURLConnection {
            val c = URL(url).openConnection() as HttpURLConnection
            c.connectTimeout = 20_000
            c.readTimeout = 60_000
            c.setRequestProperty("Accept", "application/vnd.github+json")
            c.setRequestProperty("User-Agent", "home-apps")
            if (c.responseCode !in 200..299) throw IOException("HTTP ${c.responseCode}")
            return c
        }

        private fun read(url: String): String = open(url).inputStream.use { it.readBytes().decodeToString() }

        private fun sha256(file: File): String {
            val digest = MessageDigest.getInstance("SHA-256")
            file.inputStream().use { input ->
                val buffer = ByteArray(1 shl 16)
                while (true) {
                    val n = input.read(buffer)
                    if (n < 0) break
                    digest.update(buffer, 0, n)
                }
            }
            return digest.digest().joinToString("") { "%02x".format(it) }
        }
    }
}

/** Android's installer's answers: it asks the person to confirm (opened here), or says why it didn't install. */
class UpdateReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
            PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                @Suppress("DEPRECATION")
                val confirm = intent.getParcelableExtra<Intent>(Intent.EXTRA_INTENT) ?: return
                context.startActivity(confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            }
            PackageInstaller.STATUS_SUCCESS -> AppUpdates.refused = null
            PackageInstaller.STATUS_FAILURE_ABORTED -> AppUpdates.refused = null // (the person said no)
            else -> AppUpdates.refused = "Android didn't install the update: " +
                (intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE) ?: "no reason given") + "."
        }
    }
}
