package dev.stridelog.app

import android.Manifest
import android.content.Context
import android.content.Intent
import android.hardware.Sensor
import android.hardware.SensorManager
import android.location.LocationManager
import android.os.Build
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
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import java.io.File
import kotlinx.coroutines.delay

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Shared GPX copies hold a route, so they are not kept between visits.
        File(cacheDir, "exports").deleteRecursively()
        if (RecordingState.activeId == null) {
            val database = RecordingDatabase(this)
            try {
                database.closeUnfinishedRecordings()
            } finally {
                database.close()
            }
        }
        setContent {
            MaterialTheme {
                RecorderScreen()
            }
        }
    }
}

private fun hasSensor(context: Context, type: Int): Boolean {
    val manager = context.getSystemService(Context.SENSOR_SERVICE) as SensorManager
    return manager.getDefaultSensor(type) != null
}

private fun startRecording(context: Context, type: ActivityType) {
    val intent = Intent(context, RecordingService::class.java)
        .setAction(RecordingService.ACTION_START)
        .putExtra(RecordingService.EXTRA_TYPE, type.apiName)
    ContextCompat.startForegroundService(context, intent)
}

private fun stopRecording(context: Context) {
    val intent = Intent(context, RecordingService::class.java)
        .setAction(RecordingService.ACTION_STOP)
    context.startService(intent)
}

private fun shareGpx(context: Context, database: RecordingDatabase, info: RecordingInfo) {
    val points = database.points(info.id)
    if (points.isEmpty()) {
        RecordingState.message = "That recording has no points to share."
        return
    }
    val folder = File(context.cacheDir, "exports").apply { mkdirs() }
    val file = File(folder, "stridelog-${info.id}.gpx")
    file.writeText(buildGpx(info.name, info.type, points))
    val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "application/gpx+xml"
        putExtra(Intent.EXTRA_STREAM, uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    context.startActivity(Intent.createChooser(send, "Share GPX"))
}

@Composable
private fun RecorderScreen() {
    val context = LocalContext.current
    val database = remember { RecordingDatabase(context) }
    var type by remember { mutableStateOf(ActivityType.WALK) }
    var recordings by remember { mutableStateOf(database.recordings()) }
    val settings = remember { SettingsStore(context) }
    var showSettings by remember { mutableStateOf(false) }
    val activeId = RecordingState.activeId
    val gpsFound = remember {
        (context.getSystemService(Context.LOCATION_SERVICE) as LocationManager)
            .allProviders.contains(LocationManager.GPS_PROVIDER)
    }
    val stepCounterFound = remember { hasSensor(context, Sensor.TYPE_STEP_COUNTER) }

    // Reload the list when a recording starts or stops.
    LaunchedEffect(activeId) { recordings = database.recordings() }

    // Uploads finish in the background, so look again every few seconds.
    LaunchedEffect(Unit) {
        while (true) {
            delay(3000)
            recordings = database.recordings()
        }
    }

    val permissions = remember {
        buildList {
            add(Manifest.permission.ACCESS_FINE_LOCATION)
            add(Manifest.permission.ACCESS_COARSE_LOCATION)
            add(Manifest.permission.ACTIVITY_RECOGNITION)
            if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
        }.toTypedArray()
    }
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions(),
    ) { result ->
        if (result[Manifest.permission.ACCESS_FINE_LOCATION] == true) {
            startRecording(context, type)
        } else {
            RecordingState.message = "Recording needs precise location. " +
                "Allow it in the app's permissions."
        }
    }

    Column(
        modifier = Modifier.fillMaxSize().safeDrawingPadding().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text("StrideLog", style = MaterialTheme.typography.headlineMedium)
        Text(
            "Version ${BuildConfigInfo.versionName(context)}",
            style = MaterialTheme.typography.bodySmall,
        )
        Text(
            "GPS: ${if (gpsFound) "found" else "not found"} · " +
                "Step counter: ${if (stepCounterFound) "found" else "not found"}",
            style = MaterialTheme.typography.bodySmall,
        )

        if (activeId == null) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                for (option in ActivityType.entries) {
                    FilterChip(
                        selected = type == option,
                        onClick = { type = option },
                        label = { Text(option.label) },
                    )
                }
            }
            Button(
                onClick = {
                    RecordingState.message = null
                    launcher.launch(permissions)
                },
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Start") }
        } else {
            Text("Recording: ${RecordingState.pointCount} points")
            RecordingState.sensorSteps?.let { Text("Steps (phone sensor): $it") }
            if (RecordingState.pointCount == 0) {
                Text(
                    "Waiting for a GPS signal. Stand outside with a clear view of the sky; " +
                        "the first fix can take a few minutes.",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
            RecordingState.lastAccuracyMetres?.let {
                Text("Last accuracy: ${it.toInt()} m")
            }
            Button(
                onClick = { stopRecording(context) },
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Stop") }
        }

        RecordingState.message?.let { Text(it, color = MaterialTheme.colorScheme.error) }

        TextButton(onClick = { showSettings = !showSettings }) {
            Text(if (showSettings) "Hide settings" else "Settings")
        }
        if (showSettings) {
            SettingsSection(
                settings,
                onTestRecording = {
                    database.addTestRecording(System.currentTimeMillis())
                    recordings = database.recordings()
                    UploadScheduler.enqueueIfConfigured(context)
                },
            )
        }

        Text("Recordings", style = MaterialTheme.typography.titleMedium)
        LazyColumn(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            items(recordings, key = { it.id }) { info ->
                Column {
                    Text(info.name)
                    Text(
                        "${info.pointCount} points" +
                            (info.sensorSteps?.let { " · $it sensor steps" } ?: ""),
                        style = MaterialTheme.typography.bodySmall,
                    )
                    Text(uploadStatus(info, activeId), style = MaterialTheme.typography.bodySmall)
                    Row {
                        if (info.uploadedAtMillis == null && info.id != activeId &&
                            info.pointCount > 0
                        ) {
                            TextButton(
                                onClick = {
                                    if (!settings.isConfigured()) {
                                        RecordingState.message =
                                            "Add the server address and token in Settings first."
                                    } else {
                                        database.resetUpload(info.id)
                                        UploadScheduler.enqueueIfConfigured(context)
                                        recordings = database.recordings()
                                    }
                                },
                            ) { Text("Upload") }
                        }
                        TextButton(onClick = { shareGpx(context, database, info) }) {
                            Text("Share GPX")
                        }
                        TextButton(
                            enabled = info.id != activeId,
                            onClick = {
                                database.deleteRecording(info.id)
                                recordings = database.recordings()
                            },
                        ) { Text("Delete") }
                    }
                }
            }
        }
    }
}

private fun uploadStatus(info: RecordingInfo, activeId: Long?): String = when {
    info.id == activeId -> "Recording"
    info.uploadedAtMillis != null -> "Uploaded"
    info.pointCount == 0 -> "No points, nothing to upload"
    info.uploadError != null -> info.uploadError
    else -> "Waiting to upload"
}

@Composable
private fun SettingsSection(settings: SettingsStore, onTestRecording: () -> Unit) {
    var url by remember { mutableStateOf(settings.serverUrl ?: "") }
    var token by remember { mutableStateOf("") }
    var note by remember { mutableStateOf<String?>(null) }
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        OutlinedTextField(
            value = url,
            onValueChange = { url = it },
            label = { Text("Server address (https://...)") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = token,
            onValueChange = { token = it },
            label = {
                Text(if (settings.hasToken()) "Token (saved; type to replace)" else "Token (sl_...)")
            },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            modifier = Modifier.fillMaxWidth(),
        )
        Button(
            onClick = {
                val clean = cleanServerUrl(url)
                note = when {
                    clean == null -> "The address must start with https://"
                    token.isNotEmpty() && !looksLikeToken(token) ->
                        "That does not look like a StrideLog token."
                    else -> {
                        settings.serverUrl = clean
                        if (token.isNotEmpty()) settings.saveToken(token)
                        token = ""
                        if (settings.isConfigured()) "Saved." else "Saved. Add a token to upload."
                    }
                }
            },
        ) { Text("Save") }
        note?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
        TextButton(onClick = onTestRecording) { Text("Add a test recording") }
        Text(
            "Adds a short made-up walk (not your location) to try uploads. " +
                "Delete it from the dashboard afterwards.",
            style = MaterialTheme.typography.bodySmall,
        )
    }
}
