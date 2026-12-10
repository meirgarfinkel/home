// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homedocs

import android.content.Context
import android.os.Build
import android.provider.Settings
import app.home.shell.Net
import app.homedocs.homepixcore.Core
import app.homedocs.homepixcore.Homepixcore
import java.io.File

/** One core per process (its own Tailscale, as homedocs-<phone>, and the page's way in), its state in
 * filesDir/core. */
object CoreHolder {
    @Volatile private var core: Core? = null

    fun get(context: Context): Core = core ?: synchronized(this) {
        core ?: create(context.applicationContext).also { core = it }
    }

    private fun create(context: Context): Core {
        Net.watch(context) { runCatching { Homepixcore.setInterfaces(it) } }
        val dir = File(context.filesDir, "core").apply { mkdirs() }
        return Homepixcore.newDocs(dir.path, phoneName(context)).also { it.start() }
    }

    /** The phone's own name (Settings → About phone), else its model. */
    private fun phoneName(context: Context): String =
        Settings.Global.getString(context.contentResolver, Settings.Global.DEVICE_NAME)?.takeIf { it.isNotBlank() }
            ?: Build.MODEL
}
