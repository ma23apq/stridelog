package dev.stridelog.app

import java.time.Instant
import java.util.Locale

private const val GPX_NS = "http://www.topografix.com/GPX/1/1"

// The same extension StrideLog's server writes, so accuracy survives an import.
private const val STRIDELOG_NS = "https://github.com/ma23apq/stridelog/gpx/1"

/** Characters XML 1.0 cannot contain are dropped; the rest are escaped. */
private fun xmlText(text: String): String {
    val out = StringBuilder()
    var i = 0
    while (i < text.length) {
        val cp = text.codePointAt(i)
        i += Character.charCount(cp)
        val allowed = cp == 0x9 || cp == 0xA || cp == 0xD ||
            cp in 0x20..0xD7FF || cp in 0xE000..0xFFFD || cp in 0x10000..0x10FFFF
        if (!allowed) continue
        when (cp) {
            '&'.code -> out.append("&amp;")
            '<'.code -> out.append("&lt;")
            '>'.code -> out.append("&gt;")
            '"'.code -> out.append("&quot;")
            '\''.code -> out.append("&apos;")
            else -> out.appendCodePoint(cp)
        }
    }
    return out.toString()
}

private fun number(value: Double, decimals: Int): String =
    String.format(Locale.ROOT, "%.${decimals}f", value)

/** Returns a recording as GPX 1.1 text that StrideLog's server can import. */
fun buildGpx(name: String, type: ActivityType, points: List<TrackPoint>): String {
    require(points.isNotEmpty()) { "a recording needs at least one point" }
    val out = StringBuilder()
    out.append("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n")
    out.append("<gpx version=\"1.1\" creator=\"StrideLog Android\" ")
    out.append("xmlns=\"$GPX_NS\" xmlns:stridelog=\"$STRIDELOG_NS\">\n")
    out.append("<trk><name>${xmlText(name)}</name><type>${type.apiName}</type><trkseg>\n")
    for (p in points) {
        out.append("<trkpt lat=\"${number(p.lat, 7)}\" lon=\"${number(p.lon, 7)}\">")
        if (p.elevation != null) out.append("<ele>${number(p.elevation, 2)}</ele>")
        out.append("<time>${Instant.ofEpochMilli(p.timeMillis)}</time>")
        if (p.accuracy != null) {
            out.append("<extensions><stridelog:accuracy>")
            out.append(number(p.accuracy.toDouble(), 2))
            out.append("</stridelog:accuracy></extensions>")
        }
        out.append("</trkpt>\n")
    }
    out.append("</trkseg></trk>\n</gpx>\n")
    return out.toString()
}
