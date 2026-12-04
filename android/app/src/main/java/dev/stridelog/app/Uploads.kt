package dev.stridelog.app

import java.net.URI
import java.time.Instant
import java.util.Locale

/** What an upload attempt means for the app. */
enum class UploadOutcome { OK, RETRY, AUTH, NOT_FOUND, REJECTED }

/** Decides what to do with the server's HTTP status. Only RETRY is worth repeating. */
fun classifyStatus(code: Int): UploadOutcome = when {
    code == 200 || code == 201 -> UploadOutcome.OK
    code == 401 || code == 403 -> UploadOutcome.AUTH
    code == 404 -> UploadOutcome.NOT_FOUND
    code == 408 || code == 425 || code == 429 || code >= 500 -> UploadOutcome.RETRY
    else -> UploadOutcome.REJECTED
}

/** Returns a clean https server address without a trailing slash, or null. */
fun cleanServerUrl(input: String): String? {
    val text = input.trim().trimEnd('/')
    val uri = try {
        URI(text)
    } catch (e: Exception) {
        return null
    }
    if (uri.scheme?.lowercase(Locale.ROOT) != "https") return null
    if (uri.host.isNullOrEmpty()) return null
    if (uri.rawUserInfo != null || uri.rawQuery != null || uri.rawFragment != null) return null
    return text
}

fun looksLikeToken(token: String): Boolean =
    token.startsWith("sl_") && token.length >= 10 && token.none { it.isWhitespace() }

/** A JSON string literal. Lone surrogates become U+FFFD because the server rejects them. */
fun jsonString(text: String): String {
    val out = StringBuilder("\"")
    var i = 0
    while (i < text.length) {
        val c = text[i]
        when {
            c == '"' -> out.append("\\\"")
            c == '\\' -> out.append("\\\\")
            c == '\n' -> out.append("\\n")
            c == '\r' -> out.append("\\r")
            c == '\t' -> out.append("\\t")
            c < ' ' -> out.append(String.format(Locale.ROOT, "\\u%04x", c.code))
            Character.isHighSurrogate(c) && i + 1 < text.length &&
                Character.isLowSurrogate(text[i + 1]) -> {
                out.append(c).append(text[i + 1])
                i++
            }
            Character.isSurrogate(c) -> out.append('�')
            else -> out.append(c)
        }
        i++
    }
    return out.append('"').toString()
}

private fun number(value: Double, decimals: Int): String =
    String.format(Locale.ROOT, "%.${decimals}f", value)

fun buildActivityJson(name: String, type: ActivityType, clientId: String): String =
    "{\"name\":${jsonString(name)},\"type\":${jsonString(type.apiName)}," +
        "\"client_id\":${jsonString(clientId)}}"

fun buildPointsJson(points: List<TrackPoint>): String {
    val out = StringBuilder("{\"points\":[")
    points.forEachIndexed { index, p ->
        if (index > 0) out.append(',')
        out.append("{\"lat\":${number(p.lat, 7)},\"lon\":${number(p.lon, 7)},")
        out.append("\"time\":\"${Instant.ofEpochMilli(p.timeMillis)}\"")
        if (p.elevation != null) out.append(",\"elevation\":${number(p.elevation, 2)}")
        if (p.accuracy != null) out.append(",\"accuracy\":${number(p.accuracy.toDouble(), 2)}")
        out.append('}')
    }
    return out.append("]}").toString()
}

/** The activity id in the server's reply, which starts with `"id": 12`. */
fun parseActivityId(json: String): Long? =
    Regex("\"id\"\\s*:\\s*(\\d+)").find(json)?.groupValues?.get(1)?.toLongOrNull()

fun parseErrorMessage(json: String): String? =
    Regex("\"error\"\\s*:\\s*\"([^\"]*)\"").find(json)?.groupValues?.get(1)

/** Short text for the screen. */
fun describeFailure(outcome: UploadOutcome, serverMessage: String?): String = when (outcome) {
    UploadOutcome.AUTH -> "The server refused the token. Check it in Settings."
    UploadOutcome.NOT_FOUND -> "This activity was deleted on the server, so it was not recreated."
    UploadOutcome.RETRY -> "Could not reach the server. It will try again."
    UploadOutcome.REJECTED -> "The server rejected it" +
        (serverMessage?.let { ": $it" } ?: ".")
    UploadOutcome.OK -> ""
}
