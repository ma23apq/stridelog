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
)

/** What the uploader needs to know about a recording. */
data class UploadInfo(
    val name: String,
    val type: ActivityType,
    val clientId: String?,
    val serverId: Long?,
)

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
