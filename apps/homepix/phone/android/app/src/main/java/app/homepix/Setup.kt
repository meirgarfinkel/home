// SPDX-License-Identifier: AGPL-3.0-or-later
// The first run (the phone app design): sign in with Tailscale, scan the code on the computer, say yes to sending;
// then the library.
package app.homepix

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

sealed interface SetupState {
    data object Starting : SetupState
    data class SignIn(val url: String) : SetupState
    data object Scan : SetupState
    data object AskPhotos : SetupState
    data object Library : SetupState
}

/** Which screen shows, from the core's sign-in answer ("in", a link, or "" while starting), whether this phone is
 * paired, and whether sending was asked about. */
fun setupState(signIn: String, paired: Boolean, askedPhotos: Boolean): SetupState = when {
    signIn == "" -> SetupState.Starting
    signIn != "in" -> SetupState.SignIn(signIn)
    !paired -> SetupState.Scan
    !askedPhotos -> SetupState.AskPhotos
    else -> SetupState.Library
}

@Composable
fun SetupScreen(
    state: SetupState,
    problem: String?,
    onSignIn: (String) -> Unit,
    onScan: () -> Unit,
    onSignOut: () -> Unit,
    onPhotos: (Boolean) -> Unit,
) {
    Column(
        Modifier.fillMaxSize().padding(32.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text("HomePix", style = MaterialTheme.typography.headlineLarge)
        Spacer(Modifier.height(32.dp))
        when (state) {
            SetupState.Starting -> Line("Starting…")
            is SetupState.SignIn -> {
                Line("HomePix reaches your computer through Tailscale. Use the Tailscale account your computer uses.")
                Action("Sign in with Tailscale") { onSignIn(state.url) }
            }
            SetupState.Scan -> {
                Line("On your computer, open HomePix → ☰ → Use on your phone.")
                Action("Scan the code on your computer", onScan)
            }
            SetupState.AskPhotos -> {
                Line("Send new photos to HomePix? Everything on this phone goes to your library, then each new photo, on Wi-Fi.")
                Action("Send new photos to HomePix") { onPhotos(true) }
                TextButton(onClick = { onPhotos(false) }) { Text("Not now") }
            }
            SetupState.Library -> {}
        }
        if (problem != null) {
            Spacer(Modifier.height(24.dp))
            Text(problem, color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center, modifier = Modifier.widthIn(max = 420.dp))
            if (state == SetupState.Scan) TextButton(onClick = onSignOut) { Text("Sign out of Tailscale") }
        }
    }
}

@Composable
private fun Line(text: String) {
    Text(text, textAlign = TextAlign.Center, modifier = Modifier.widthIn(max = 420.dp).padding(bottom = 24.dp))
}

@Composable
private fun Action(label: String, onClick: () -> Unit) {
    Button(onClick = onClick, colors = ButtonDefaults.buttonColors()) { Text(label) }
}
