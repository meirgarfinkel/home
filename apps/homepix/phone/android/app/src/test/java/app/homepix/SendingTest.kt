// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homepix

import androidx.work.NetworkType
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import kotlinx.coroutines.launch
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

class SendingRunTest {
    @Test fun aRunThatEndsByItselfStopsNothing() = kotlinx.coroutines.runBlocking {
        var stops = 0
        val problem = sendStoppable(send = { null }, stop = { stops++ })
        assertEquals(null, problem)
        assertEquals(0, stops) // (another job's run, going on, isn't stopped)
    }

    @Test fun aCancelledJobStopsItsRun() = kotlinx.coroutines.runBlocking {
        val released = java.util.concurrent.CountDownLatch(1)
        val started = java.util.concurrent.CountDownLatch(1)
        var stops = 0
        val job = launch(kotlinx.coroutines.Dispatchers.Default) {
            sendStoppable(send = { started.countDown(); released.await(); null }, stop = { stops++; released.countDown() })
        }
        started.await()
        job.cancel()
        job.join()
        assertEquals(1, stops)
    }

    @Test fun openingTheAppKeepsAGalleryJobGoing() {
        assertEquals(androidx.work.ExistingWorkPolicy.KEEP, watchPolicy(changed = false))
        assertEquals(androidx.work.ExistingWorkPolicy.REPLACE, watchPolicy(changed = true))
    }
}
