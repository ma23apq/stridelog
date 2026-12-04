package dev.stridelog.app

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** What the screen shows about the recording the service is making right now. */
object RecordingState {
    var activeId by mutableStateOf<Long?>(null)
    var pointCount by mutableStateOf(0)
    var lastAccuracyMetres by mutableStateOf<Float?>(null)
    var message by mutableStateOf<String?>(null)
    var sensorSteps by mutableStateOf<Long?>(null)
}
