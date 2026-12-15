// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeview

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.setContent
import androidx.browser.customtabs.CustomTabsIntent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.imePadding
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
import androidx.core.net.toUri
import app.home.shell.HomeTheme
import app.home.shell.AppUpdates
import app.home.shell.WebPage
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
        // Watching a camera, the screen stays on (the app open is the monitor; closed or the screen off, nothing
        // plays: the design's non-goal).
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        setContent { HomeTheme { App() } }
    }
}

@Composable
private fun App() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var state by remember { mutableStateOf<SetupState>(SetupState.Starting) }
    var problem by remember { mutableStateOf<String?>(null) }
    var address by remember { mutableStateOf<String?>(null) }
    var full by remember { mutableStateOf(false) } // (Full: the picture runs under where the bars were)

    LaunchedEffect(Unit) {
        while (true) {
            val next = withContext(Dispatchers.IO) {
                runCatching {
                    val core = CoreHolder.get(context)
                    setupState(core.signIn(), core.paired())
                }.onFailure { problem = it.message }.getOrDefault(SetupState.Starting)
            }
            if (next != state) problem = null
            state = next
            if (state == SetupState.View && address == null) {
                address = withContext(Dispatchers.IO) { runCatching { CoreHolder.get(context).pageAddress() }.getOrNull() }
            }
            delay(if (state == SetupState.View) 5000 else 1000)
        }
    }

    Box(if (full) Modifier.fillMaxSize() else Modifier.fillMaxSize().safeDrawingPadding().imePadding()) {
        val page = address
        if (state == SetupState.View && page != null) {
            val activity = LocalActivity.current
            val screen = remember(activity) { activity?.let { Screen(it) { on -> full = on } } }
            val updates = remember { AppUpdates(context, "homeview-android") }
            WebPage(page, bridgeName = "HomeViewApp", bridge = screen, updates = updates)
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
                                    runCatching { CoreHolder.get(context).connect(raw) }.exceptionOrNull()?.message
                                }
                            }
                        }
                        .addOnFailureListener { problem = "The camera couldn't read a code. Try again." }
                },
                onSignOut = {
                    scope.launch { withContext(Dispatchers.IO) { runCatching { CoreHolder.get(context).signOut() } } }
                    address = null
                },
            )
        }
    }
}
