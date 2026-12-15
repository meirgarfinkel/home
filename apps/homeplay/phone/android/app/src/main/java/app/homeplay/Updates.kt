// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import app.home.shell.AppUpdates
import app.home.shell.LocalPaper
import app.home.shell.PaperButton
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** ☰ → Updates: this app's version, and a newer one from the releases page (AppUpdates), installed by Android. */
@Composable
fun UpdatesScreen(onBack: () -> Unit, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val updates = remember { AppUpdates(context, "homeplay-android") }
    val scope = rememberCoroutineScope()
    var offer by remember { mutableStateOf<AppUpdates.Offer?>(null) }
    var said by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }

    fun run(quiet: Boolean = false, job: () -> String?) {
        busy = true
        said = null
        scope.launch {
            val answer = withContext(Dispatchers.IO) { runCatching(job).getOrElse { it.message ?: "Couldn't update." } }
            if (!quiet) said = AppUpdates.refused?.also { AppUpdates.refused = null } ?: answer
            busy = false
        }
    }
    val check = { quiet: Boolean ->
        run(quiet) {
            val found = updates.check()
            scope.launch { offer = found }
            if (found == null) "This is the newest version." else null
        }
    }
    LaunchedEffect(Unit) { check(true) }

    Column(modifier.fillMaxSize()) {
        PageHeading("Updates", "Back", onBack)
        val look = LocalPaper.current
        Column(Modifier.padding(20.dp, 8.dp), Arrangement.spacedBy(10.dp)) {
            Text("HomePlay ${updates.version}", color = look.muted, style = look.body)
            offer?.let { Text("HomePlay ${it.version} is ready.", color = look.ink, style = look.body) }
            said?.let { Text(it, color = look.muted, style = look.body) }
            val ready = offer
            if (ready != null) {
                PaperButton("Update", { run { updates.install(ready); "Android asks you to confirm the update." } }, primary = true, enabled = !busy)
            } else {
                PaperButton("Check now", { check(false) }, enabled = !busy)
            }
        }
    }
}
