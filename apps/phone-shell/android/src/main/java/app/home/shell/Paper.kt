// SPDX-License-Identifier: AGPL-3.0-or-later
// The design system's material for native screens: sheets of paper with their shadows, lit edges and grain, drawn from
// the same tokens and textures as the web pages (docs/DESIGN-SYSTEM.md).
package app.home.shell

import android.content.res.Resources
import android.graphics.BitmapFactory
import android.graphics.BitmapShader
import android.graphics.BlendMode
import android.graphics.BlurMaskFilter
import android.graphics.LinearGradient
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Shader
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.LocalIndication
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.LocalTextStyle
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.CacheDrawScope
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin

/** One theme's values from the design tokens, ready to draw with. */
class PaperLook internal constructor(internal val css: Css, resources: Resources) {
    private fun color(name: String) = Color(css.color("color-$name"))

    private fun radius(name: String) = css.number("radius-$name").dp

    val page = color("layer-0")
    val bar = color("layer-1")
    val control = color("layer-2")
    val dialog = color("layer-3")
    val dialogControl = color("layer-4")
    val well = color("well")
    val ink = color("ink")
    val muted = color("muted")
    val accent = color("accent-fill")
    val onAccent = color("accent-on-fill")
    val accentText = color("accent-text")
    val focus = color("focus")

    val buttonRadius = radius("button")
    val fieldRadius = radius("field")
    val menuRadius = radius("menu")
    val barRadius = radius("bar")
    val dialogRadius = radius("dialog")
    val rowRadius = radius("row")
    val pebble = css.number("size-pebble").dp

    val title = type("title")
    val body = type("body").copy(lineHeight = (css.number("type-body-size") * css.number("type-body-line-height")).sp)
    val ui = type("ui")
    val small = type("small")
    val tiny = type("tiny")

    internal val control2 = css.shadows("elevation-control")
    internal val pressed = css.shadows("elevation-pressed")
    internal val pebbleShadow = css.shadows("elevation-pebble")
    internal val barShadow = css.shadows("elevation-bar")
    internal val dialogShadow = css.shadows("elevation-dialog")
    internal val thumb = css.shadows("elevation-thumb")
    private val sunkEdge = css.shadows("light-sunk-edge")
    internal val field = css.shadows("elevation-field") + sunkEdge
    internal val track = css.shadows("elevation-track") + sunkEdge
    internal val face = css.gradient("light-face")
    internal val pebbleFace = css.gradient("light-face-pebble")

    internal val grain = Texture(resources, R.drawable.paper_grain, "grain", blend("grain"))
    internal val fibre = Texture(resources, R.drawable.paper_fibre, "fibre", BlendMode.MULTIPLY)
    internal val controlGrain = Texture(resources, R.drawable.paper_control, "control", blend("control"))

    private fun blend(name: String) = BlendMode.valueOf(css.word("texture-$name-blend").uppercase())

    private fun type(name: String) =
        TextStyle(fontFamily = INTER, fontSize = css.number("type-$name-size").sp, fontWeight = FontWeight(css.number("type-$name-weight").toInt()))

    /** A tile and how it lies on the paper. */
    internal inner class Texture(resources: Resources, id: Int, name: String, blend: BlendMode) {
        private val tile = css.number("texture-$name-tile")
        private val opacity = css.number("texture-$name-opacity")
        private val bitmap = BitmapFactory.decodeResource(resources, id)
        private val blend = blend

        fun paint(density: Float) =
            Paint().apply {
                val scale = tile * density / bitmap.width
                shader =
                    BitmapShader(bitmap, Shader.TileMode.REPEAT, Shader.TileMode.REPEAT).apply {
                        setLocalMatrix(Matrix().apply { setScale(scale, scale) })
                    }
                alpha = (opacity * 255).toInt()
                blendMode = blend
                isFilterBitmap = true
            }
    }
}

@OptIn(ExperimentalTextApi::class)
private val INTER =
    FontFamily(
        listOf(400, 500, 650).map {
            Font(R.font.inter, FontWeight(it), variationSettings = FontVariation.Settings(FontVariation.weight(it)))
        },
    )

val LocalPaper = staticCompositionLocalOf<PaperLook> { error("Wrap the screen in PaperTheme") }

/** A screen made of paper: [HomeTheme]'s colours, the page's two textures, Inter, and the values the controls use. */
@Composable
fun PaperTheme(content: @Composable () -> Unit) {
    val dark = isSystemInDarkTheme()
    val resources = LocalContext.current.resources
    val look = remember(dark, resources) { PaperLook(Css(Tokens.base + if (dark) Tokens.night else Tokens.day), resources) }
    HomeTheme {
        CompositionLocalProvider(
            LocalPaper provides look,
            LocalContentColor provides look.ink,
            LocalTextStyle provides look.ui,
            LocalIndication provides PressShade(look.ink, look.focus),
        ) {
            Box(Modifier.fillMaxSize().paperPage(look)) { content() }
        }
    }
}

/** The page itself: layer 0 with its grain and fibre, for a screen that covers another. */
fun Modifier.paperPage(look: PaperLook) =
    drawWithCache {
        val grain = look.grain.paint(density)
        val fibre = look.fibre.paint(density)
        onDrawBehind {
            drawRect(look.page)
            drawIntoCanvas {
                it.nativeCanvas.drawRect(0f, 0f, size.width, size.height, grain)
                it.nativeCanvas.drawRect(0f, 0f, size.width, size.height, fibre)
            }
        }
    }

/** A sheet with the bar's shadow (layer 1), or whatever [color] it is given. */
@Composable
fun Modifier.paperSheet(radius: Dp = LocalPaper.current.barRadius, color: Color = LocalPaper.current.bar): Modifier {
    val look = LocalPaper.current
    return paper(look, radius, color, look.barShadow)
}

/**
 * One piece of paper: [shadows] around and inside a rounded rectangle of [color]. While [pressed] goes from 0 to 1 they
 * give way to [pressedShadows] and the face dims.
 */
internal fun Modifier.paper(
    look: PaperLook,
    radius: Dp,
    color: Color,
    shadows: List<Shadow>,
    face: Gradient? = null,
    textured: Boolean = false,
    pressedShadows: List<Shadow> = emptyList(),
    dim: Boolean = false,
    pressed: () -> Float = { 0f },
) = drawWithCache {
    val r = minOf(radius.toPx(), size.minDimension / 2)
    val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = android.graphics.Color.argb(color.alpha, color.red, color.green, color.blue) }
    val light = face?.let { lit(it) }
    val grain = if (textured) look.controlGrain.paint(density) else null
    val rest = shadows.reversed().map { drawn(it, r) }
    val sunk = pressedShadows.reversed().map { drawn(it, r) }
    val (w, h) = size.width to size.height
    val dimBy = 1 - look.css.number("motion-press-dim")
    onDrawWithContent {
        val p = pressed()
        drawIntoCanvas { c ->
            val canvas = c.nativeCanvas
            rest.forEach { if (!it.inset) it.draw(canvas, 1 - p) }
            sunk.forEach { if (!it.inset) it.draw(canvas, p) }
            canvas.drawRoundRect(0f, 0f, w, h, r, r, fill)
            light?.let { canvas.drawRoundRect(0f, 0f, w, h, r, r, it) }
            grain?.let { canvas.drawRoundRect(0f, 0f, w, h, r, r, it) }
            rest.forEach { if (it.inset) it.draw(canvas, 1 - p) }
            sunk.forEach { if (it.inset) it.draw(canvas, p) }
        }
        drawContent()
        if (dim && p > 0) {
            drawRoundRect(Color.Black, alpha = dimBy * p, cornerRadius = androidx.compose.ui.geometry.CornerRadius(r))
        }
    }
}

/** CSS's gradient line: along the angle, as long as the box is in that direction. */
private fun CacheDrawScope.lit(g: Gradient): Paint {
    val a = Math.toRadians(g.angle.toDouble())
    val (dx, dy) = sin(a).toFloat() to -cos(a).toFloat()
    val half = (abs(size.width * dx) + abs(size.height * dy)) / 2
    val (cx, cy) = size.width / 2 to size.height / 2
    return Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader =
            LinearGradient(cx - dx * half, cy - dy * half, cx + dx * half, cy + dy * half, intArrayOf(g.color, g.color and 0xFFFFFF),
                floatArrayOf(0f, g.end), Shader.TileMode.CLAMP)
    }
}

private class DrawnShadow(val inset: Boolean, private val shape: Path, private val clip: Path?, private val paint: Paint) {
    private val alpha = paint.alpha

    fun draw(canvas: android.graphics.Canvas, strength: Float) {
        if (strength <= 0 || alpha == 0) return
        paint.alpha = (alpha * strength).toInt().coerceIn(0, 255)
        if (clip == null) {
            canvas.drawPath(shape, paint)
        } else {
            canvas.save()
            canvas.clipPath(clip)
            canvas.drawPath(shape, paint)
            canvas.restore()
        }
    }
}

private fun CacheDrawScope.drawn(s: Shadow, r: Float): DrawnShadow {
    val (x, y, blur, spread) = listOf(s.x.dp.toPx(), s.y.dp.toPx(), s.blur.dp.toPx(), s.spread.dp.toPx())
    val paint =
        Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = s.color
            // (a CSS blur is twice the softness (sigma); Android's radius is (sigma - 0.5) / 0.57735)
            val soft = (blur / 2 - 0.5f) / 0.57735f
            if (soft > 0) maskFilter = BlurMaskFilter(soft, BlurMaskFilter.Blur.NORMAL)
        }
    val grow = if (s.inset) -spread else spread
    val box = RectF(x - grow, y - grow, size.width + x + grow, size.height + y + grow)
    val corner = (r + grow).coerceAtLeast(0f)
    if (!s.inset) return DrawnShadow(false, Path().apply { addRoundRect(box, corner, corner, Path.Direction.CW) }, null, paint)
    val far = blur * 2 + abs(x) + abs(y) + 4
    val frame =
        Path().apply {
            fillType = Path.FillType.EVEN_ODD
            addRect(-far, -far, size.width + far, size.height + far, Path.Direction.CW)
            addRoundRect(box, corner, corner, Path.Direction.CW)
        }
    val edge = Path().apply { addRoundRect(0f, 0f, size.width, size.height, r, r, Path.Direction.CW) }
    return DrawnShadow(true, frame, edge, paint)
}
