// SPDX-License-Identifier: AGPL-3.0-or-later
// The first run's screen, as both apps show it: the app's name, then one step at a time (a line saying what to
// do, one button), and what went wrong under it.
package app.home.shell

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

@Composable
fun SetupColumn(title: String, problem: String?, step: @Composable ColumnScope.() -> Unit, afterProblem: @Composable ColumnScope.() -> Unit = {}) {
    Column(
        Modifier.fillMaxSize().padding(32.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(title, style = MaterialTheme.typography.headlineLarge)
        Spacer(Modifier.height(32.dp))
        step()
        if (problem != null) {
            Spacer(Modifier.height(24.dp))
            Text(problem, color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center, modifier = Modifier.widthIn(max = 420.dp))
            afterProblem()
        }
    }
}

@Composable
fun SetupLine(text: String) {
    Text(text, textAlign = TextAlign.Center, modifier = Modifier.widthIn(max = 420.dp).padding(bottom = 24.dp))
}

@Composable
fun SetupAction(label: String, onClick: () -> Unit) {
    Button(onClick = onClick, colors = ButtonDefaults.buttonColors()) { Text(label) }
}
