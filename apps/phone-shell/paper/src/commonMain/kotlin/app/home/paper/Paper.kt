// SPDX-License-Identifier: AGPL-3.0-or-later
// The design system's material for native screens: sheets of paper with their shadows, lit edges and grain, drawn from
// the same tokens and textures as the web pages (docs/DESIGN-SYSTEM.md). The same code draws on Android and the iPhone.
package app.home.paper

import androidx.compose.foundation.LocalIndication
import androidx.compose.foundation.background
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.CacheDrawScope
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Canvas
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.LinearGradientShader
import androidx.compose.ui.graphics.Paint
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.ImageShader
import androidx.compose.ui.graphics.TileMode
import androidx.compose.ui.unit.IntSize
import kotlin.math.roundToInt
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.home.paper.resources.Res
import app.home.paper.resources.inter
import app.home.paper.resources.paper_control
import app.home.paper.resources.paper_fibre
import app.home.paper.resources.paper_grain
import org.jetbrains.compose.resources.Font
import org.jetbrains.compose.resources.imageResource
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin

/** A paint that blurs what it draws by [sigma] pixels: each platform's own. */
internal expect fun softPaint(sigma: Float): Paint

/** Drags at the screen's edges go to this control, not to Android's back gesture; nothing elsewhere. */
internal expect fun Modifier.ownTheEdges(): Modifier

/** The three textures' tiles, as loaded. */
class PaperTiles(internal val grain: ImageBitmap, internal val fibre: ImageBitmap, internal val control: ImageBitmap)

/** One theme's values from the design tokens, ready to draw with. */
class PaperLook internal constructor(internal val css: Css, tiles: PaperTiles, private val inter: FontFamily) {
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

    internal val grain = Texture(tiles.grain, "grain", blend("grain"))
    internal val fibre = Texture(tiles.fibre, "fibre", BlendMode.Multiply)
    internal val controlGrain = Texture(tiles.control, "control", blend("control"))

    private fun blend(name: String) =
        when (val word = css.word("texture-$name-blend")) {
            "multiply" -> BlendMode.Multiply
            "overlay" -> BlendMode.Overlay
            "soft-light" -> BlendMode.Softlight
            "screen" -> BlendMode.Screen
            "normal" -> BlendMode.SrcOver
            else -> error("No blend $word")
        }

    private fun type(name: String) =
        TextStyle(fontFamily = inter, fontSize = css.number("type-$name-size").sp, fontWeight = FontWeight(css.number("type-$name-weight").toInt()))

    /** A tile and how it lies on the paper. */
    internal inner class Texture(private val image: ImageBitmap, name: String, private val blend: BlendMode) {
        private val tile = css.number("texture-$name-tile")
        private val opacity = css.number("texture-$name-opacity")

        fun paint(density: Float) =
            Paint().apply {
                shader = ImageShader(scaled(image, (tile * density).roundToInt().coerceAtLeast(1)), TileMode.Repeated, TileMode.Repeated)
                alpha = opacity
                blendMode = blend
                filterQuality = FilterQuality.Low
            }
    }
}

val LocalPaper = staticCompositionLocalOf<PaperLook> { error("Wrap the screen in PaperTheme") }

/** A screen made of paper: the design's colours for Material's own parts, the page's two textures, Inter, and the values the controls use. */
@Composable
fun PaperTheme(content: @Composable () -> Unit) {
    val dark = isSystemInDarkTheme()
    val tiles = PaperTiles(imageResource(Res.drawable.paper_grain), imageResource(Res.drawable.paper_fibre), imageResource(Res.drawable.paper_control))
    val inter = FontFamily(listOf(400, 500, 650).map { Font(Res.font.inter, FontWeight(it), variationSettings = FontVariation.Settings(FontVariation.weight(it))) })
    val look = remember(dark, tiles, inter) { PaperLook(Css(Tokens.base + if (dark) Tokens.night else Tokens.day), tiles, inter) }
    MaterialColours(look, dark) {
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
                it.drawRect(0f, 0f, size.width, size.height, grain)
                it.drawRect(0f, 0f, size.width, size.height, fibre)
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
    val fill = Paint().apply { this.color = color }
    val light = face?.let { lit(it) }
    val grain = if (textured) look.controlGrain.paint(density) else null
    val rest = shadows.reversed().map { drawn(it, r) }
    val sunk = pressedShadows.reversed().map { drawn(it, r) }
    val (w, h) = size.width to size.height
    val dimBy = 1 - look.css.number("motion-press-dim")
    onDrawWithContent {
        val p = pressed()
        drawIntoCanvas { canvas ->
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
            drawRoundRect(Color.Black, alpha = dimBy * p, cornerRadius = CornerRadius(r))
        }
    }
}

/** CSS's gradient line: along the angle, as long as the box is in that direction. */
private fun CacheDrawScope.lit(g: Gradient): Paint {
    val a = g.angle * PI / 180
    val (dx, dy) = sin(a).toFloat() to -cos(a).toFloat()
    val half = (abs(size.width * dx) + abs(size.height * dy)) / 2
    val (cx, cy) = size.width / 2 to size.height / 2
    return Paint().apply {
        shader =
            LinearGradientShader(Offset(cx - dx * half, cy - dy * half), Offset(cx + dx * half, cy + dy * half),
                listOf(Color(g.color), Color(g.color and 0xFFFFFF)), listOf(0f, g.end))
    }
}

private class DrawnShadow(val inset: Boolean, private val shape: Path, private val clip: Path?, private val paint: Paint) {
    private val alpha = paint.alpha

    fun draw(canvas: Canvas, strength: Float) {
        if (strength <= 0 || alpha == 0f) return
        paint.alpha = (alpha * strength).coerceIn(0f, 1f)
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
        (if (blur > 0) softPaint(blur / 2) else Paint()).apply { color = Color(s.color) } // (a CSS blur is twice sigma)
    val grow = if (s.inset) -spread else spread
    val box = Rect(x - grow, y - grow, size.width + x + grow, size.height + y + grow)
    val corner = CornerRadius((r + grow).coerceAtLeast(0f))
    if (!s.inset) return DrawnShadow(false, Path().apply { addRoundRect(RoundRect(box, corner)) }, null, paint)
    val far = blur * 2 + abs(x) + abs(y) + 4
    val frame =
        Path().apply {
            fillType = PathFillType.EvenOdd
            addRect(Rect(-far, -far, size.width + far, size.height + far))
            addRoundRect(RoundRect(box, corner))
        }
    val edge = Path().apply { addRoundRect(RoundRect(Rect(0f, 0f, size.width, size.height), CornerRadius(r))) }
    return DrawnShadow(true, frame, edge, paint)
}

/** [image] redrawn [side] pixels square, so that it tiles at the token's size. */
private fun scaled(image: ImageBitmap, side: Int): ImageBitmap {
    val out = ImageBitmap(side, side)
    Canvas(out).drawImageRect(image, dstSize = IntSize(side, side), paint = Paint().apply { filterQuality = FilterQuality.Medium })
    return out
}

/** Material's own parts (text fields' cursors, the menu's surface) in the design's colours. */
@Composable
private fun MaterialColours(look: PaperLook, dark: Boolean, content: @Composable () -> Unit) {
    val start = if (dark) darkColorScheme() else lightColorScheme()
    val scheme =
        start.copy(primary = look.accent, onPrimary = look.onAccent, background = look.page, surface = look.page,
            onBackground = look.ink, onSurface = look.ink, secondary = look.accentText)
    MaterialTheme(colorScheme = scheme) {
        Surface(Modifier.fillMaxSize().background(scheme.background), color = scheme.background) { content() }
    }
}
