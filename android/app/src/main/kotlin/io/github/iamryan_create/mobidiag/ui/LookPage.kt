package io.github.iamryan_create.mobidiag.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import io.github.iamryan_create.mobidiag.R

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun LookPage(taste: Taste) {
    val look = LocalLook.current
    Page("Look", back = true) {
        item {
            Pane(title = "Background") {
                Row(Modifier.fillMaxWidth().padding(top = 4.dp).selectableGroup(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Ground.entries.forEach { ground ->
                        val chosen = ground == taste.ground
                        Text(
                            ground.title,
                            Modifier.weight(1f).clip(CircleShape).background(if (chosen) look.accent else look.line)
                                .selectable(chosen, role = Role.RadioButton) { taste.choose(ground = ground) }.padding(vertical = 14.dp),
                            style = MaterialTheme.typography.labelLarge,
                            color = if (chosen) look.accentInk else look.ink,
                            textAlign = TextAlign.Center,
                        )
                    }
                }
            }
        }
        item {
            Pane(title = "Colour") {
                FlowRow(Modifier.fillMaxWidth().padding(top = 4.dp).selectableGroup(), horizontalArrangement = Arrangement.SpaceBetween, maxItemsInEachRow = 3) {
                    Accent.entries.forEach { accent ->
                        val chosen = accent == taste.accent
                        val colour = if (look.dark) accent.onBlack else accent.onWhite
                        Column(
                            Modifier.widthIn(min = 92.dp).clip(RoundedCornerShape(16.dp)).selectable(chosen, role = Role.RadioButton) { taste.choose(accent = accent) }.padding(8.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                        ) {
                            Box(
                                Modifier.size(48.dp).border(2.dp, if (chosen) colour else look.ground.copy(alpha = 0f), CircleShape).padding(5.dp).background(colour, CircleShape),
                                contentAlignment = Alignment.Center,
                            ) { if (chosen) Glyph(R.drawable.ic_check, look.accentInk, size = 20.dp) }
                            Text(accent.title, Modifier.padding(top = 4.dp), style = MaterialTheme.typography.bodySmall, color = if (chosen) look.ink else look.ink2)
                        }
                    }
                }
            }
        }
    }
}
