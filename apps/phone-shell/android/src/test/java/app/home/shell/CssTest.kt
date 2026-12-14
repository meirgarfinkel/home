// SPDX-License-Identifier: AGPL-3.0-or-later
package app.home.shell

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The design's values as the native controls read them, from the real tokens. */
class CssTest {
    private val day = Css(Tokens.base + Tokens.day)
    private val night = Css(Tokens.base + Tokens.night)

    @Test fun colours() {
        assertEquals(0xFFE9EBED.toInt(), day.color("color-layer-0"))
        assertEquals(0xFF1B1C21.toInt(), night.color("color-layer-0"))
        assertEquals(0x2E141E28, day.color("color-shadow")) // rgba(20,30,40,0.18)
        assertEquals(0, day.color("color-edge-dark")) // transparent
    }

    @Test fun lengthsNumbersAndTimes() {
        assertEquals(11f, day.number("radius-button"))
        assertEquals(40f, day.number("motion-press"))
        assertEquals(0.95f, day.number("motion-squish"))
    }

    @Test fun shadowsKeepTheirOrderAndColours() {
        val control = day.shadows("elevation-control")
        assertEquals(Shadow(false, 0f, 0f, 0f, 1f, 0), control[0])
        assertEquals(Shadow(true, 0f, 1f, 0f, 0f, day.color("color-edge-control")), control[1])
        assertEquals(Shadow(false, 0f, 3f, 6f, -2f, day.color("color-shadow")), control[3])
        assertEquals(4, control.size)
        assertEquals(2, night.shadows("light-sunk-edge").size)
    }

    @Test fun everyShadowTokenCanBeRead() {
        for (css in listOf(day, night)) {
            for (name in Tokens.base.keys.filter { it.startsWith("elevation-") }) assertTrue(name, css.shadows(name).isNotEmpty())
        }
    }

    @Test fun theLitFaceIsOnlyThereAtNight() {
        assertNull(day.gradient("light-face"))
        assertEquals(Gradient(180f, 0x12FFFFFF, 0.6f), night.gradient("light-face"))
        assertEquals(Gradient(160f, 0x14FFFFFF, 0.6f), night.gradient("light-face-pebble"))
    }
}
