// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homepix

import org.junit.Assert.assertEquals
import org.junit.Test

class SetupTest {
    @Test fun startingUntilTailscaleSays() =
        assertEquals(SetupState.Starting, setupState(signIn = "", paired = false, askedPhotos = false))

    @Test fun aSignInLinkMeansSignIn() =
        assertEquals(SetupState.SignIn("https://login.tailscale.com/a/x"), setupState("https://login.tailscale.com/a/x", false, false))

    @Test fun signedOutAgainEvenWhenPaired() =
        assertEquals(SetupState.SignIn("https://login.tailscale.com/a/y"), setupState("https://login.tailscale.com/a/y", true, true))

    @Test fun inButNotPairedMeansScan() = assertEquals(SetupState.Scan, setupState("in", paired = false, askedPhotos = false))

    @Test fun pairedButNotAskedMeansAskPhotos() = assertEquals(SetupState.AskPhotos, setupState("in", paired = true, askedPhotos = false))

    @Test fun pairedAndAskedMeansTheLibrary() = assertEquals(SetupState.Library, setupState("in", paired = true, askedPhotos = true))
}
