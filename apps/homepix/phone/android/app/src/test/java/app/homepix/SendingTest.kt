// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homepix

import androidx.work.NetworkType
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SendingTest {
    @Test fun wifiOnlyAndNotOnLowBattery() {
        val c = constraintsFor(mobileData = false)
        assertEquals(NetworkType.UNMETERED, c.requiredNetworkType)
        assertTrue(c.requiresBatteryNotLow())
    }

    @Test fun mobileDataWhenTurnedOn() {
        val c = constraintsFor(mobileData = true)
        assertEquals(NetworkType.CONNECTED, c.requiredNetworkType)
        assertTrue(c.requiresBatteryNotLow())
    }
}
