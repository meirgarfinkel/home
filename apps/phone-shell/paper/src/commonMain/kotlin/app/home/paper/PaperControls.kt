// SPDX-License-Identifier: AGPL-3.0-or-later
// The design system's controls for native screens, as packages/design/src/components has them for the web pages.
package app.home.paper

import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.LinearOutSlowInEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsDraggedAsState
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentWidth
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.LocalMinimumInteractiveComponentSize
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.material3.minimumInteractiveComponentSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.State
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.BiasAlignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import app.home.paper.resources.Res
import app.home.paper.resources.ic_check
import app.home.paper.resources.ic_x
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.painterResource
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.progressBarRangeInfo
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.setProgress
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog

private val RELEASE = CubicBezierEasing(.2f, 1.1f, .4f, 1f)

/** 0 at rest, 1 pressed: down at once, back up a little slower (motion.press, motion.release). */
@Composable
private fun pressing(interactions: MutableInteractionSource): State<Float> {
    val pressed by interactions.collectIsPressedAsState()
    val css = LocalPaper.current.css
    val time = css.number(if (pressed) "motion-press" else "motion-release").toInt()
    return animateFloatAsState(if (pressed) 1f else 0f, tween(time, easing = if (pressed) LinearOutSlowInEasing else RELEASE), label = "press")
}

/** The design's short buzz, then what the press does. */
@Composable
private fun buzzing(action: () -> Unit): () -> Unit {
    val haptics = LocalHapticFeedback.current
    return {
        haptics.performHapticFeedback(HapticFeedbackType.VirtualKey)
        action()
    }
}

/** The keyboard's focus ring, 2 dp outside the control. */
@Composable
private fun Modifier.focusRing(focused: Boolean, radius: Dp): Modifier {
    if (!focused) return this
    val color = LocalPaper.current.focus
    return drawWithContent {
        drawContent()
        val gap = 2.75.dp.toPx()
        drawRoundRect(color, Offset(-gap, -gap), Size(size.width + 2 * gap, size.height + 2 * gap),
            CornerRadius(minOf(radius.toPx(), size.minDimension / 2) + gap), Stroke(1.5.dp.toPx()))
    }
}

@Composable
fun PaperButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    primary: Boolean = false,
    enabled: Boolean = true,
    onDialog: Boolean = false,
) {
    val look = LocalPaper.current
    val interactions = remember { MutableInteractionSource() }
    val press = pressing(interactions)
    val focused by interactions.collectIsFocusedAsState()
    val color = if (!enabled) look.bar else if (primary) look.accent else if (onDialog) look.dialogControl else look.control
    Box(
        modifier
            .alpha(if (enabled) 1f else 0.6f)
            .focusRing(focused, look.buttonRadius)
            .paper(look, look.buttonRadius, color, if (enabled) look.control2 else emptyList(), look.face.takeIf { enabled },
                textured = true, pressedShadows = look.pressed, dim = true) { press.value }
            .clickable(interactions, null, enabled, role = Role.Button, onClick = buzzing(onClick))
            .heightIn(min = 44.dp)
            .padding(horizontal = 16.dp, vertical = 10.dp),
        Alignment.Center,
    ) {
        Text(label, color = if (!enabled) look.muted else if (primary) look.onAccent else look.ink, maxLines = 1)
    }
}

/**
 * A round button with only an icon, named [name] for those who can't see it. With [on] it is a switch, filled with the
 * accent while on; [state] says its state in words when on and off aren't enough.
 */
@Composable
fun Pebble(
    icon: DrawableResource,
    name: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    size: Dp = LocalPaper.current.pebble,
    primary: Boolean = false,
    on: Boolean? = null,
    state: String? = null,
    enabled: Boolean = true,
) {
    val look = LocalPaper.current
    val interactions = remember { MutableInteractionSource() }
    val press = pressing(interactions)
    val focused by interactions.collectIsFocusedAsState()
    val filled = primary || on == true
    val squish = 1 - look.css.number("motion-squish")
    val click = buzzing(onClick)
    Box(
        modifier
            .minimumInteractiveComponentSize()
            .size(size)
            .graphicsLayer {
                scaleX = 1 - squish * press.value
                scaleY = scaleX
            }.alpha(if (enabled) 1f else 0.6f)
            .focusRing(focused, size)
            .paper(look, size, if (filled) look.accent else look.control, if (enabled) look.pebbleShadow else emptyList(),
                look.pebbleFace.takeIf { enabled }, textured = true, pressedShadows = look.pressed) { press.value }
            .then(
                if (on == null) Modifier.clickable(interactions, null, enabled, role = Role.Button, onClick = click)
                else Modifier.toggleable(on, interactions, null, enabled, Role.Switch) { click() },
            ).semantics {
                contentDescription = name
                if (state != null) stateDescription = state
            },
        Alignment.Center,
    ) {
        Icon(painterResource(icon), null, Modifier.size(size / 2), if (filled) look.onAccent else if (enabled) look.ink else look.muted)
    }
}

/** Choices side by side in a well; the chosen one is raised. */
@Composable
fun <T> Segmented(options: List<Pair<T, String>>, chosen: T, onChoose: (T) -> Unit, modifier: Modifier = Modifier) {
    val look = LocalPaper.current
    Row(modifier.paper(look, look.fieldRadius, look.well, look.field).padding(3.dp), Arrangement.spacedBy(2.dp)) {
        options.forEach { (value, label) ->
            val on = value == chosen
            val interactions = remember { MutableInteractionSource() }
            val press = pressing(interactions)
            val focused by interactions.collectIsFocusedAsState()
            val raised =
                if (!on) Modifier
                else Modifier.paper(look, look.buttonRadius, look.control, look.control2, look.face, textured = true,
                    pressedShadows = look.pressed, dim = true) { press.value }
            Box(
                Modifier
                    .weight(1f)
                    .focusRing(focused, look.buttonRadius)
                    .then(raised)
                    .selectable(on, interactions, null, role = Role.Tab, onClick = buzzing { onChoose(value) })
                    .heightIn(min = 42.dp),
                Alignment.Center,
            ) { Text(label, color = if (on) look.ink else look.muted) }
        }
    }
}

/** A field cut into the paper. [onClear], if given, shows a cross while there is text. */
@Composable
fun PaperField(
    text: String,
    onChange: (String) -> Unit,
    placeholder: String,
    modifier: Modifier = Modifier,
    icon: DrawableResource? = null,
    onClear: (() -> Unit)? = null,
    keyboard: KeyboardOptions = KeyboardOptions.Default,
    actions: KeyboardActions = KeyboardActions.Default,
) {
    val look = LocalPaper.current
    val interactions = remember { MutableInteractionSource() }
    val focused by interactions.collectIsFocusedAsState()
    BasicTextField(
        text,
        onChange,
        modifier
            .focusRing(focused, look.fieldRadius)
            .paper(look, look.fieldRadius, look.well, look.field)
            .semantics { contentDescription = placeholder },
        textStyle = look.ui.copy(color = look.ink),
        singleLine = true,
        keyboardOptions = keyboard,
        keyboardActions = actions,
        interactionSource = interactions,
        cursorBrush = SolidColor(look.accentText),
    ) { input ->
        Row(Modifier.height(44.dp).padding(start = 12.dp), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
            if (icon != null) Icon(painterResource(icon), null, Modifier.size(17.dp), look.muted)
            Box(Modifier.weight(1f)) {
                if (text.isEmpty()) Text(placeholder, color = look.muted, maxLines = 1, overflow = TextOverflow.Ellipsis)
                input()
            }
            if (onClear != null && text.isNotEmpty()) {
                Box(Modifier.size(44.dp).clickable(onClickLabel = "Clear", role = Role.Button, onClick = onClear), Alignment.Center) {
                    Icon(painterResource(Res.drawable.ic_x), "Clear", Modifier.size(16.dp), look.muted)
                }
            } else {
                Box(Modifier.width(4.dp))
            }
        }
    }
}

/** A slider named [name]: a track cut into the paper and a thumb that squishes while it is held. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PaperSlider(
    value: Float,
    onChange: (Float) -> Unit,
    onDone: () -> Unit,
    range: ClosedFloatingPointRange<Float>,
    name: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    state: String? = null,
) {
    val look = LocalPaper.current
    val interactions = remember { MutableInteractionSource() }
    val dragged by interactions.collectIsDraggedAsState()
    val pressed by interactions.collectIsPressedAsState()
    val focused by interactions.collectIsFocusedAsState()
    val held = dragged || pressed
    // Without this the slider is always at least 48 dp tall
    CompositionLocalProvider(LocalMinimumInteractiveComponentSize provides 0.dp) {
        Slider(
            value,
            onChange,
            // Near the screen's edge a drag would otherwise count as Android's back gesture
            modifier.height(40.dp).ownTheEdges().semantics {
                contentDescription = name
                if (state != null) stateDescription = state
            },
            enabled,
            valueRange = range,
            onValueChangeFinished = onDone,
            interactionSource = interactions,
            thumb = {
                val size = 22.dp * (if (held) look.css.number("motion-squish") else 1f)
                Box(Modifier.size(22.dp).focusRing(focused, 22.dp), Alignment.Center) {
                    Box(Modifier.size(size).paper(look, size, look.control, if (held) look.pressed else look.thumb))
                }
            },
            track = {
                val span = it.valueRange.endInclusive - it.valueRange.start
                Track(if (span > 0) (it.value - it.valueRange.start) / span else 0f, 6.dp, Modifier.fillMaxWidth())
            },
        )
    }
}

/**
 * How far along something is (0 to 1), as a thin line that can be slid. Unlike [PaperSlider] it takes little room and
 * leaves taps to whatever it is on. [onSlide] gets where the finger is, and null once it is over; [onDone] where it was let go.
 */
@Composable
fun LineSlider(
    part: Float,
    onSlide: (Float?) -> Unit,
    onDone: (Float) -> Unit,
    name: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    state: String? = null,
) {
    val look = LocalPaper.current
    val slide by rememberUpdatedState(onSlide)
    val done by rememberUpdatedState(onDone)
    var held by remember { mutableStateOf(false) }
    val shown = part.coerceIn(0f, 1f)
    Box(
        modifier
            .height(24.dp)
            .ownTheEdges()
            .semantics(mergeDescendants = true) {
                contentDescription = name
                if (state != null) stateDescription = state
                progressBarRangeInfo = ProgressBarRangeInfo(shown, 0f..1f)
                if (enabled) {
                    setProgress {
                        done(it.coerceIn(0f, 1f))
                        true
                    }
                }
            }.pointerInput(enabled) {
                if (!enabled) return@pointerInput
                var at = 0f
                fun to(x: Float) {
                    at = (x / size.width).coerceIn(0f, 1f)
                    slide(at)
                }
                fun over() {
                    held = false
                    slide(null)
                }
                detectHorizontalDragGestures(
                    onDragStart = {
                        held = true
                        to(it.x)
                    },
                    onDragEnd = {
                        done(at)
                        over()
                    },
                    onDragCancel = ::over,
                ) { change, _ ->
                    change.consume()
                    to(change.position.x)
                }
            },
        Alignment.CenterStart,
    ) {
        Track(shown, if (held) 6.dp else 3.dp, Modifier.fillMaxWidth())
        if (enabled) {
            val size = if (held) 18.dp else 10.dp
            Box(Modifier.fillMaxWidth().wrapContentWidth(BiasAlignment.Horizontal(shown * 2 - 1))) {
                Box(Modifier.size(size).background(look.accent, CircleShape))
            }
        }
    }
}

@Composable
private fun Track(part: Float, height: Dp, modifier: Modifier) {
    val look = LocalPaper.current
    Box(modifier.height(height).paper(look, height, look.well, look.track)) {
        Box(
            Modifier.fillMaxHeight().fillMaxWidth(part.coerceIn(0f, 1f)).drawWithContent {
                drawRoundRect(look.accent, cornerRadius = CornerRadius(size.height / 2))
            },
        )
    }
}

/** A question with its two answers, over the page. */
@Composable
fun PaperDialog(title: String, text: String, confirm: String, onConfirm: () -> Unit, onDismiss: () -> Unit) =
    PaperDialog(title, confirm, onConfirm, onDismiss) {
        Text(text, Modifier.padding(top = 6.dp, bottom = 20.dp), color = LocalPaper.current.muted, style = LocalPaper.current.body)
    }

/** A dialog over the page: its [title], its [content] (fields, words), then Cancel and [confirm]. */
@Composable
fun PaperDialog(title: String, confirm: String, onConfirm: () -> Unit, onDismiss: () -> Unit, content: @Composable ColumnScope.() -> Unit) =
    Dialog(onDismissRequest = onDismiss) { PaperDialogCard(title, confirm, onConfirm, onDismiss, content) }

/** A [PaperDialog]'s card, for a dialog that brings its own window. */
@Composable
fun PaperDialogCard(title: String, confirm: String, onConfirm: () -> Unit, onDismiss: () -> Unit, content: @Composable ColumnScope.() -> Unit) {
    val look = LocalPaper.current
    Column(
        // (the padding is room for the shadow: the dialog's window ends where this does)
        Modifier.padding(16.dp).widthIn(max = 440.dp).fillMaxWidth().paper(look, look.dialogRadius, look.dialog, look.dialogShadow).padding(20.dp),
    ) {
        Text(title, Modifier.semantics { heading() }, color = look.ink, style = look.title)
        content()
        Row(Modifier.align(Alignment.End), Arrangement.spacedBy(10.dp)) {
            PaperButton("Cancel", onDismiss, onDialog = true)
            PaperButton(confirm, onConfirm, primary = true, onDialog = true)
        }
    }
}

/** A menu by whatever it is placed in. */
@Composable
fun PaperMenu(open: Boolean, onDismiss: () -> Unit, rows: @Composable ColumnScope.() -> Unit) {
    val look = LocalPaper.current
    DropdownMenu(open, onDismiss, Modifier.widthIn(min = 200.dp).padding(horizontal = 8.dp), shape = RoundedCornerShape(look.menuRadius),
        containerColor = look.control, shadowElevation = 8.dp, content = rows)
}

/** A row of a [PaperMenu] that does something or leads somewhere. */
@Composable
fun PaperMenuAction(label: String, onClick: () -> Unit) =
    Box(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick).heightIn(min = 46.dp).padding(horizontal = 12.dp), Alignment.CenterStart) {
        Text(label, color = LocalPaper.current.ink)
    }

/** Whether something is chosen, as a small box beside its name; the row they are in is what's pressed. */
@Composable
fun PaperTick(on: Boolean) {
    val look = LocalPaper.current
    Box(Modifier.size(24.dp).paper(look, 7.dp, if (on) look.accent else look.well, look.track), Alignment.Center) {
        if (on) Icon(painterResource(Res.drawable.ic_check), null, Modifier.size(16.dp), look.onAccent)
    }
}

/** One choice of a [PaperMenu], ticked when it is the current one. */
@Composable
fun PaperMenuChoice(label: String, chosen: Boolean, onClick: () -> Unit) {
    val look = LocalPaper.current
    Row(
        Modifier.fillMaxWidth().selectable(chosen, role = Role.RadioButton, onClick = onClick).heightIn(min = 46.dp).padding(horizontal = 12.dp),
        Arrangement.SpaceBetween,
        Alignment.CenterVertically,
    ) {
        Text(label, color = look.ink)
        if (chosen) Icon(painterResource(Res.drawable.ic_check), null, Modifier.size(18.dp), look.accentText)
    }
}
