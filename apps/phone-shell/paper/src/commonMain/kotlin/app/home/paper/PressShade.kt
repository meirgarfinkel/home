// SPDX-License-Identifier: AGPL-3.0-or-later
package app.home.paper

import androidx.compose.foundation.IndicationNodeFactory
import androidx.compose.foundation.interaction.FocusInteraction
import androidx.compose.foundation.interaction.InteractionSource
import androidx.compose.foundation.interaction.PressInteraction
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.ContentDrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.node.DelegatableNode
import androidx.compose.ui.node.DrawModifierNode
import androidx.compose.ui.node.invalidateDraw
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

/** How a pressed row looks: a shade over it, at once, with no ripple; and the focus ring for a keyboard. */
internal data class PressShade(private val ink: Color, private val focus: Color) : IndicationNodeFactory {
    override fun create(interactionSource: InteractionSource): DelegatableNode = Node(interactionSource, ink, focus)

    private class Node(private val source: InteractionSource, private val ink: Color, private val focus: Color) :
        Modifier.Node(), DrawModifierNode {
        private var pressed = false
        private var focused = false

        override fun onAttach() {
            coroutineScope.launch {
                source.interactions.collect {
                    when (it) {
                        is PressInteraction.Press -> pressed = true
                        is PressInteraction.Release, is PressInteraction.Cancel -> pressed = false
                        is FocusInteraction.Focus -> focused = true
                        is FocusInteraction.Unfocus -> focused = false
                    }
                    invalidateDraw()
                }
            }
        }

        override fun ContentDrawScope.draw() {
            val corner = CornerRadius(9.dp.toPx())
            if (pressed) drawRoundRect(ink, alpha = 0.07f, cornerRadius = corner)
            drawContent()
            if (focused) drawRoundRect(focus, cornerRadius = corner, style = Stroke(1.5.dp.toPx()))
        }
    }
}
