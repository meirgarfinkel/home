// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homepix

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.browser.customtabs.CustomTabsIntent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.edit
import androidx.core.net.toUri
import app.home.shell.HomeTheme
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { HomeTheme { App() } }
    }
}

private const val PREFS = "homepix"
private const val ASKED_PHOTOS = "askedPhotos"

fun prefs(context: Context) = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

@Composable
private fun App() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var state by remember { mutableStateOf<SetupState>(SetupState.Starting) }
    var problem by remember { mutableStateOf<String?>(null) }
    var address by remember { mutableStateOf<String?>(null) }
    var asked by remember { mutableStateOf(prefs(context).getBoolean(ASKED_PHOTOS, false)) }
    var settings by remember { mutableStateOf(false) }
    val askPhotos = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        Sending.schedule(context) // (allowed or not: without photos, a run does nothing until they are)
    }
    LaunchedEffect(Unit) { Sending.schedule(context) } // (each time the app opens: today's rules, and a send now)

    LaunchedEffect(asked) {
        while (true) {
            val next = withContext(Dispatchers.IO) {
                runCatching {
                    val core = CoreHolder.get(context)
                    setupState(core.signIn(), core.paired(), asked)
                }.onFailure { problem = it.message }.getOrDefault(SetupState.Starting)
            }
            if (next != state) problem = null
            state = next
            if (state == SetupState.Library && address == null) {
                address = withContext(Dispatchers.IO) { runCatching { CoreHolder.get(context).pageAddress() }.getOrNull() }
            }
            delay(if (state == SetupState.Library) 5000 else 1000)
        }
    }

    Box(Modifier.fillMaxSize().safeDrawingPadding()) {
        val page = address
        val signOut = {
            Sending.stop(context)
            scope.launch { withContext(Dispatchers.IO) { runCatching { CoreHolder.get(context).signOut() } } }
            address = null
            settings = false
        }
        if (settings) {
            BackHandler { settings = false }
            AppSettingsScreen(context, onAskPhotos = { askPhotos.launch(photoPermissions()) }, onSignOut = { signOut() }, onDone = { settings = false })
        } else if (state == SetupState.Library && page != null) {
            LibraryPage(CoreHolder.get(context), page, onSettings = { settings = true })
        } else {
            SetupScreen(
                state = state,
                problem = problem,
                onSignIn = { url -> CustomTabsIntent.Builder().build().launchUrl(context, url.toUri()) },
                onScan = {
                    val options = GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
                    GmsBarcodeScanning.getClient(context, options).startScan()
                        .addOnSuccessListener { code ->
                            val raw = code.rawValue ?: return@addOnSuccessListener
                            scope.launch {
                                problem = withContext(Dispatchers.IO) {
                                    runCatching { CoreHolder.get(context).pair(raw) }.exceptionOrNull()?.message
                                }
                            }
                        }
                        .addOnFailureListener { problem = "The camera couldn't read a code. Try again." }
                },
                onSignOut = { signOut() },
                onPhotos = { yes ->
                    prefs(context).edit { putBoolean(ASKED_PHOTOS, true).putBoolean(SENDING, yes) }
                    asked = true
                    if (yes) askPhotos.launch(photoPermissions())
                },
            )
        }
    }
}
