// SPDX-License-Identifier: AGPL-3.0-or-later
package app.home.paper

import kotlin.math.roundToInt

/** One box-shadow, in dp. The colour is ARGB. */
internal data class Shadow(val inset: Boolean, val x: Float, val y: Float, val blur: Float, val spread: Float, val color: Int)

/** Light falling on a face: this colour fading to nothing at [end] (0 to 1) along [angle] (CSS degrees). */
internal data class Gradient(val angle: Float, val color: Int, val end: Float)

/** Reads the design tokens' CSS values: only the forms packages/design/tokens uses. */
internal class Css(private val values: Map<String, String>) {
    private val reference = Regex("""var\(--ds-([a-z0-9-]+)\)""")

    private fun text(name: String): String =
        reference.replace(values[name] ?: error("No design token $name")) { text(it.groupValues[1]) }

    fun color(name: String) = colorOf(text(name))

    /** A length, a time or a plain number, without its unit. */
    fun number(name: String) = numberOf(text(name))

    fun word(name: String) = text(name)

    fun shadows(name: String): List<Shadow> =
        split(text(name), ',').map { shadow ->
            val parts = split(shadow, ' ')
            val inset = parts.first() == "inset"
            val lengths = parts.drop(if (inset) 1 else 0).dropLast(1).map(::numberOf)
            Shadow(inset, lengths[0], lengths[1], lengths.getOrElse(2) { 0f }, lengths.getOrElse(3) { 0f }, colorOf(parts.last()))
        }

    fun gradient(name: String): Gradient? {
        val value = text(name)
        if (value == "none") return null
        val parts = split(value.removePrefix("linear-gradient(").removeSuffix(")"), ',')
        val angle = parts.first().takeIf { it.endsWith("deg") }?.let { numberOf(it) }
        val (from, to) = parts.takeLast(2)
        return Gradient(angle ?: 180f, colorOf(from), numberOf(split(to, ' ').last()) / 100)
    }

    private fun numberOf(text: String) = text.trim().trimEnd { it.isLetter() || it == '%' }.toFloat()

    private fun colorOf(text: String): Int {
        val t = text.trim()
        if (t == "transparent") return 0
        if (t.startsWith("#")) return (0xFF000000 or t.drop(1).toLong(16)).toInt()
        val (r, g, b, a) = t.removePrefix("rgba(").removeSuffix(")").split(',').map { it.trim().toFloat() }
        return ((a * 255).roundToInt() shl 24) or (r.toInt() shl 16) or (g.toInt() shl 8) or b.toInt()
    }

    /** Splits at [at], but not inside brackets. */
    private fun split(text: String, at: Char): List<String> {
        var depth = 0
        val parts = mutableListOf(StringBuilder())
        for (c in text) {
            if (c == '(') depth++
            if (c == ')') depth--
            if (c == at && depth == 0) parts += StringBuilder() else parts.last().append(c)
        }
        return parts.map { it.toString().trim() }.filter { it.isNotEmpty() }
    }
}
