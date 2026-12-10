// SPDX-License-Identifier: AGPL-3.0-or-later
// The first run: sign in with Tailscale, scan the code on the computer; then HomeDocs itself.
package app.homedocs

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
    data object Docs : SetupState
}

/** Which screen shows, from the core's sign-in answer ("in", a link, or "" while starting) and whether this phone
 * knows its computer. */
fun setupState(signIn: String, connected: Boolean): SetupState = when {
    signIn == "" -> SetupState.Starting
    signIn != "in" -> SetupState.SignIn(signIn)
    !connected -> SetupState.Scan
    else -> SetupState.Docs
}

@Composable
fun SetupScreen(state: SetupState, problem: String?, onSignIn: (String) -> Unit, onScan: () -> Unit, onSignOut: () -> Unit) {
    SetupColumn(
        title = "HomeDocs",
        problem = problem,
        step = {
            when (state) {
                SetupState.Starting -> SetupLine("Starting…")
                is SetupState.SignIn -> {
                    SetupLine("HomeDocs reaches your computer through Tailscale. Use the Tailscale account your computer uses.")
                    SetupAction("Sign in with Tailscale") { onSignIn(state.url) }
                }
                SetupState.Scan -> {
                    SetupLine("On your computer, open HomeDocs → ☰ → Use on your phone.")
                    SetupAction("Scan the code on your computer", onScan)
                }
                SetupState.Docs -> {}
            }
        },
        afterProblem = { if (state == SetupState.Scan) TextButton(onClick = onSignOut) { Text("Sign out of Tailscale") } },
    )
}
