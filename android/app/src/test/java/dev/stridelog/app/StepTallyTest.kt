package dev.stridelog.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class StepTallyTest {
    @Test
    fun noReadingsGiveNoCount() {
        assertNull(StepTally().steps())
    }

    @Test
    fun theCountIsTheDifferenceFromTheFirstReading() {
        val tally = StepTally()
        listOf(1200f, 1210f, 1250f, 1300f).forEach(tally::add)
        assertEquals(100L, tally.steps())
    }

    @Test
    fun oneReadingMeansZeroSteps() {
        val tally = StepTally()
        tally.add(5000f)
        assertEquals(0L, tally.steps())
    }

    @Test
    fun repeatedReadingsDoNotAddSteps() {
        val tally = StepTally()
        listOf(10f, 10f, 10f).forEach(tally::add)
        assertEquals(0L, tally.steps())
    }

    @Test
    fun aRestartDropsTheCountForGood() {
        val tally = StepTally()
        listOf(8000f, 8040f, 15f).forEach(tally::add)
        assertNull(tally.steps())
        tally.add(500f)
        assertNull(tally.steps())
    }

    @Test
    fun sensorStepsJsonMatchesTheServer() {
        assertEquals("{\"steps\":1234}", buildSensorStepsJson(1234))
        assertEquals("{\"steps\":0}", buildSensorStepsJson(0))
    }
}
