// SPDX-License-Identifier: AGPL-3.0-or-later
// The first run (the phone app design): sign in with Tailscale, scan the code on the computer, say yes to sending;
// then the library.
package app.homepix

import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import app.home.shell.SetupAction
import app.home.shell.SetupColumn
import app.home.shell.SetupLine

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
    SetupColumn(
        title = "HomePix",
        problem = problem,
        step = {
            when (state) {
                SetupState.Starting -> SetupLine("Starting…")
                is SetupState.SignIn -> {
                    SetupLine("HomePix reaches your computer through Tailscale. Use the Tailscale account your computer uses.")
                    SetupAction("Sign in with Tailscale") { onSignIn(state.url) }
                }
                SetupState.Scan -> {
                    SetupLine("On your computer, open HomePix → ☰ → Use on your phone.")
                    SetupAction("Scan the code on your computer", onScan)
                }
                SetupState.AskPhotos -> {
                    SetupLine("Send new photos to HomePix? Everything on this phone goes to your library, then each new photo, on Wi-Fi.")
                    SetupAction("Send new photos to HomePix") { onPhotos(true) }
                    TextButton(onClick = { onPhotos(false) }) { Text("Not now") }
                }
                SetupState.Library -> {}
            }
        },
        afterProblem = { if (state == SetupState.Scan) TextButton(onClick = onSignOut) { Text("Sign out of Tailscale") } },
    )
}
