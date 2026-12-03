package dev.stridelog.app

import java.time.Instant
import java.time.ZoneOffset
import org.junit.Assert.assertEquals
import org.junit.Test

class RecordingTest {
    @Test
    fun defaultNameShowsTypeAndLocalTime() {
        val start = Instant.parse("2026-12-03T15:40:00Z")
        assertEquals("Walk 3 Dec 15:40", defaultName(ActivityType.WALK, start, ZoneOffset.UTC))
        assertEquals("Ride 3 Dec 16:40", defaultName(ActivityType.CYCLE, start, ZoneOffset.ofHours(1)))
    }

    @Test
    fun typesMatchTheServerNames() {
        assertEquals(listOf("walk", "run", "cycle"), ActivityType.entries.map { it.apiName })
    }

    @Test
    fun unknownTypeCountsAsAWalk() {
        assertEquals(ActivityType.WALK, ActivityType.fromApiName("swim"))
        assertEquals(ActivityType.CYCLE, ActivityType.fromApiName("cycle"))
    }
}
