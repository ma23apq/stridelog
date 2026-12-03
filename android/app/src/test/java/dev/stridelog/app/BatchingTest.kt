package dev.stridelog.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BatchingTest {
    @Test
    fun emptyListGivesNoBatches() {
        assertTrue(splitIntoBatches(emptyList<Int>()).isEmpty())
    }

    @Test
    fun lastBatchHoldsTheRemainder() {
        val batches = splitIntoBatches((1..1200).toList())
        assertEquals(listOf(500, 500, 200), batches.map { it.size })
    }

    @Test
    fun orderIsKept() {
        val batches = splitIntoBatches(listOf(1, 2, 3, 4, 5), size = 2)
        assertEquals(listOf(listOf(1, 2), listOf(3, 4), listOf(5)), batches)
    }

    @Test(expected = IllegalArgumentException::class)
    fun zeroSizeIsRejected() {
        splitIntoBatches(listOf(1), size = 0)
    }

    @Test
    fun batchSizeIsBelowTheServerLimit() {
        assertTrue(UPLOAD_BATCH_SIZE <= 5000)
    }
}
