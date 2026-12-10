// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homedocs

import org.junit.Assert.assertEquals
import org.junit.Test

class SetupTest {
    @Test
    fun startsThenSignsInThenScansThenShowsHomeDocs() {
        assertEquals(SetupState.Starting, setupState("", false))
        assertEquals(SetupState.SignIn("https://login.example/a"), setupState("https://login.example/a", false))
        assertEquals(SetupState.Scan, setupState("in", false))
        assertEquals(SetupState.Docs, setupState("in", true))
    }
}
