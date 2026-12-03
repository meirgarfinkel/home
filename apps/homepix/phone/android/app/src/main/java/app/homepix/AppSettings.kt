// SPDX-License-Identifier: AGPL-3.0-or-later
// The app's own settings (☰ → Sending from this phone): sending on or off, mobile data, what was sent last and any
// problem in words, Send now, sign out.
package app.homepix

import android.content.Context
import android.text.format.DateUtils
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.core.content.edit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import org.json.JSONObject

/** What sending is doing, in words, from the core's status (JSON) and the last run's problem. */
fun sendingWords(status: String?, problem: String?, now: Long = System.currentTimeMillis()): List<String> {
    val s = status?.let { runCatching { JSONObject(it) }.getOrNull() }
    val out = ArrayList<String>()
    if (s != null && s.optBoolean("sending")) {
        out += "Sending: ${s.optInt("left")} left"
    }
    val last = s?.optDouble("lastSent", 0.0) ?: 0.0
    if (last > 0) {
        val ago = DateUtils.getRelativeTimeSpanString((last * 1000).toLong(), now, DateUtils.MINUTE_IN_MILLIS).toString()
        out += "Last sent $ago"
    }
    val p = problem?.takeIf { it.isNotBlank() } ?: s?.optString("problem")?.takeIf { it.isNotBlank() }
    if (p != null) out += p
    if (out.isEmpty()) out += "Nothing sent yet"
    return out
}

/** The core's status if it has anything (a run this time the app's been running), else the last run's, saved. */
private fun freshest(live: String?, saved: String?): String? {
    val s = live?.let { runCatching { JSONObject(it) }.getOrNull() } ?: return saved
    return if (s.optBoolean("sending") || s.optDouble("lastSent", 0.0) > 0) live else saved
}

@Composable
fun AppSettingsScreen(context: Context, onAskPhotos: () -> Unit, onSignOut: () -> Unit, onDone: () -> Unit) {
    val p = prefs(context)
    var sending by remember { mutableStateOf(p.getBoolean(SENDING, false)) }
    var mobile by remember { mutableStateOf(p.getBoolean(MOBILE_DATA, false)) }
    var words by remember { mutableStateOf(listOf<String>()) }
    LaunchedEffect(Unit) {
        while (true) {
            words = withContext(Dispatchers.IO) {
                val live = runCatching { CoreHolder.get(context).status() }.getOrNull()
                sendingWords(freshest(live, p.getString("lastStatus", null)), p.getString("problem", null))
            }
            delay(2000)
        }
    }
    Column(Modifier.fillMaxSize().padding(24.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Text("Sending from this phone", style = MaterialTheme.typography.headlineSmall)
        Setting("Send new photos to HomePix", sending) { on ->
            sending = on
            p.edit { putBoolean(SENDING, on) }
            if (on && !canReadPhotos(context)) onAskPhotos()
            Sending.schedule(context, changed = true)
        }
        Setting("Use mobile data too", mobile) { on ->
            mobile = on
            p.edit { putBoolean(MOBILE_DATA, on) }
            Sending.schedule(context, changed = true)
        }
        Text(if (mobile) "Sends on any network." else "Sends on Wi-Fi only.", color = MaterialTheme.colorScheme.onSurfaceVariant)
        words.forEach { Text(it) }
        if (sending) OutlinedButton(onClick = { Sending.now(context) }) { Text("Send now") }
        Spacer(Modifier.height(8.dp))
        OutlinedButton(onClick = onSignOut) { Text("Sign out of Tailscale") }
        Button(onClick = onDone) { Text("Done") }
    }
}

@Composable
private fun Setting(label: String, on: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().widthIn(max = 520.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(label, Modifier.weight(1f))
        Switch(checked = on, onCheckedChange = onChange)
    }
}
