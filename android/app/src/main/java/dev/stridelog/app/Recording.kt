package dev.stridelog.app

import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

enum class ActivityType(val apiName: String, val label: String) {
    WALK("walk", "Walk"),
    RUN("run", "Run"),
    CYCLE("cycle", "Ride"),
    ;

    companion object {
        /** The server's name for a type; anything unknown counts as a walk. */
        fun fromApiName(name: String): ActivityType =
            entries.firstOrNull { it.apiName == name } ?: WALK
    }
}

/** One GPS fix. Time is milliseconds since 1970 in UTC, as Android reports it. */
data class TrackPoint(
    val timeMillis: Long,
    val lat: Double,
    val lon: Double,
    val elevation: Double?,
    val accuracy: Float?,
)

data class RecordingInfo(
    val id: Long,
    val name: String,
    val type: ActivityType,
    val startedAtMillis: Long,
    val finishedAtMillis: Long?,
    val pointCount: Int,
    val uploadedAtMillis: Long? = null,
    val uploadError: String? = null,
    val sensorSteps: Long? = null,
)

/** What the uploader needs to know about a recording. */
data class UploadInfo(
    val name: String,
    val type: ActivityType,
    val clientId: String?,
    val serverId: Long?,
    val sensorSteps: Long? = null,
)

const val TEST_RECORDING_NAME = "Test walk (made-up route)"
const val TEST_SENSOR_STEPS = 200L

/**
 * A short invented walk for trying uploads without going outside. It is a slow stroll
 * north from a made-up spot in the Atlantic, one point a second, ending at endMillis.
 * It never uses the phone's real location.
 */
fun fakeWalk(endMillis: Long, seconds: Int = 120): List<TrackPoint> {
    require(seconds > 0) { "a test walk needs at least one second" }
    return (0 until seconds).map { i ->
        TrackPoint(
            timeMillis = endMillis - (seconds - 1 - i) * 1000L,
            lat = 10.0 + i * 1.4 / METRES_PER_DEGREE,
            lon = 10.0 + 0.00002 * Math.sin(i / 10.0),
            elevation = 10.0,
            accuracy = 5f,
        )
    }
}

private const val METRES_PER_DEGREE = 111_195.0

/** For example "Walk 3 Dec 15:40". */
fun defaultName(
    type: ActivityType,
    startedAt: Instant,
    zone: ZoneId = ZoneId.systemDefault(),
): String {
    val text = DateTimeFormatter.ofPattern("d MMM HH:mm", Locale.ENGLISH)
        .withZone(zone)
        .format(startedAt)
    return "${type.label} $text"
}
