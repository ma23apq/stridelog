package dev.stridelog.app

import kotlin.math.abs
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TestRecordingTest {
    private val end = 1_796_310_000_000L

    @Test
    fun oneIncreasingPointPerSecondEndingAtTheGivenTime() {
        val walk = fakeWalk(end, seconds = 120)
        assertEquals(120, walk.size)
        assertEquals(end, walk.last().timeMillis)
        assertEquals(end - 119_000L, walk.first().timeMillis)
        assertTrue(walk.zipWithNext().all { (a, b) -> b.timeMillis - a.timeMillis == 1000L })
    }

    @Test
    fun theRouteIsAShortSlowStroll() {
        val walk = fakeWalk(end)
        val metresNorth = (walk.last().lat - walk.first().lat) * 111_195.0
        assertTrue("walked $metresNorth m", metresNorth in 150.0..190.0)
        assertTrue(walk.all { abs(it.lon - 10.0) < 0.0001 })
    }

    @Test
    fun itNeverUsesARealPlaceNearTheUser() {
        assertTrue(fakeWalk(end).all { it.lat in 10.0..10.01 && it.lon in 9.99..10.01 })
    }

    @Test
    fun pointsAreGoodEnoughForTheServerFilter() {
        assertTrue(fakeWalk(end).all { (it.accuracy ?: 99f) <= 30f })
    }

    @Test(expected = IllegalArgumentException::class)
    fun zeroSecondsIsRejected() {
        fakeWalk(end, seconds = 0)
    }
}
