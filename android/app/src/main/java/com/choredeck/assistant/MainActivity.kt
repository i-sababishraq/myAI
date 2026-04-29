package com.choredeck.assistant

import android.Manifest
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class FlashCardUi(
    val title: String,
    val reason: String,
    val source: String,
    val confidence: Int,
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    ChoreDeckScreen()
                }
            }
        }
    }
}

@Composable
fun ChoreDeckScreen() {
    var text by remember { mutableStateOf("") }
    var cameraEnabled by remember { mutableStateOf(true) }
    var emailEnabled by remember { mutableStateOf(true) }
    val cards = remember {
        mutableStateListOf(
            FlashCardUi(
                title = "Reset the kitchen counter",
                reason = "High-visibility chore before the next meal block.",
                source = "Demo routine",
                confidence = 86,
            )
        )
    }

    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) {}
    val cameraLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.TakePicturePreview()
    ) { bitmap ->
        if (bitmap != null) {
            cards.add(0, FlashCardUi(
                title = "Review captured chore area",
                reason = "Photo captured. Send it to the Gemma endpoint to generate visual cards.",
                source = "From photo",
                confidence = 72,
            ))
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(18.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        Text("ChoreDeck AI", style = MaterialTheme.typography.headlineSmall)
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            SourceToggle("Email", emailEnabled) { emailEnabled = it }
            SourceToggle("Camera", cameraEnabled) { cameraEnabled = it }
        }
        LazyColumn(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            items(cards) { card ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(
                        modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(card.title, style = MaterialTheme.typography.titleMedium)
                        Text(card.reason, style = MaterialTheme.typography.bodyMedium)
                        Text("${card.source} - ${card.confidence}% confidence")
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(onClick = {}) { Text("Approve") }
                            Button(onClick = {}) { Text("Done") }
                        }
                    }
                }
            }
        }
        OutlinedTextField(
            value = text,
            onValueChange = { text = it },
            modifier = Modifier.fillMaxWidth(),
            placeholder = { Text("What needs doing?") },
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = {
                permissionLauncher.launch(arrayOf(
                    Manifest.permission.RECORD_AUDIO,
                    Manifest.permission.CAMERA,
                    Manifest.permission.POST_NOTIFICATIONS,
                ))
            }) {
                Text("Perms")
            }
            Button(onClick = { cameraLauncher.launch(null) }, enabled = cameraEnabled) {
                Text("Photo")
            }
            Button(onClick = {
                if (text.isNotBlank()) {
                    cards.add(0, FlashCardUi(
                        title = "Finish chore: ${text.trim()}",
                        reason = "Generated from typed context.",
                        source = "From text",
                        confidence = 88,
                    ))
                    text = ""
                }
            }) {
                Text("Create")
            }
        }
    }
}

@Composable
fun SourceToggle(label: String, checked: Boolean, onCheckedChange: (Boolean) -> Unit) {
    Row {
        Checkbox(checked = checked, onCheckedChange = onCheckedChange)
        Text(label, modifier = Modifier.padding(top = 12.dp))
    }
}
