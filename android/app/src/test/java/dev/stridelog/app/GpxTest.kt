package dev.stridelog.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class GpxTest {
    // 2026-12-03T15:00:00.500Z
    private val time = 1_796_310_000_500L

    private fun point(accuracy: Float? = 4.5f, elevation: Double? = 61.256) =
        TrackPoint(time, 51.3190123, -0.5590456, elevation, accuracy)

    @Test
    fun writesTheTrackPointWithFixedDecimals() {
        val gpx = buildGpx("Morning", ActivityType.WALK, listOf(point()))
        assertTrue(gpx.contains("<trkpt lat=\"51.3190123\" lon=\"-0.5590456\">"))
        assertTrue(gpx.contains("<ele>61.26</ele>"))
        assertTrue(gpx.contains("<time>2026-12-03T15:00:00.500Z</time>"))
        assertTrue(gpx.contains("<type>walk</type>"))
    }

    @Test
    fun accuracyUsesStrideLogExtension() {
        val gpx = buildGpx("Walk", ActivityType.RUN, listOf(point()))
        assertTrue(gpx.contains("xmlns:stridelog=\"https://github.com/ma23apq/stridelog/gpx/1\""))
        assertTrue(gpx.contains("<stridelog:accuracy>4.50</stridelog:accuracy>"))
    }

    @Test
    fun missingElevationAndAccuracyAreLeftOut() {
        val gpx = buildGpx("Walk", ActivityType.WALK, listOf(point(accuracy = null, elevation = null)))
        assertFalse(gpx.contains("<ele>"))
        assertFalse(gpx.contains("<stridelog:accuracy>"))
    }

    @Test
    fun nameIsEscapedAndIllegalCharactersAreDropped() {
        val gpx = buildGpx("A & B <c>\u0001\"'", ActivityType.CYCLE, listOf(point()))
        assertTrue(gpx.contains("<name>A &amp; B &lt;c&gt;&quot;&apos;</name>"))
        assertTrue(gpx.contains("<type>cycle</type>"))
    }

    @Test
    fun anUnpairedSurrogateIsDropped() {
        val gpx = buildGpx("Walk\uD800", ActivityType.WALK, listOf(point()))
        assertTrue(gpx.contains("<name>Walk</name>"))
    }

    @Test
    fun pointsKeepTheirOrder() {
        val later = point().copy(timeMillis = time + 1000)
        val gpx = buildGpx("Walk", ActivityType.WALK, listOf(point(), later))
        assertTrue(gpx.indexOf("15:00:00.500Z") < gpx.indexOf("15:00:01.500Z"))
        assertEquals(2, Regex("<trkpt ").findAll(gpx).count())
    }

    @Test(expected = IllegalArgumentException::class)
    fun emptyRecordingIsRejected() {
        buildGpx("Walk", ActivityType.WALK, emptyList())
    }
}
