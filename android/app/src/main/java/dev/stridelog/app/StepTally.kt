package dev.stridelog.app

/**
 * Turns the phone's step counter into the steps taken during one recording.
 *
 * Android's counter is the total since the phone last restarted, so only the
 * difference between the first and the last reading means anything. A reading lower
 * than the one before means the phone restarted, so the count is dropped rather
 * than guessed. The first step after starting may not be counted.
 */
class StepTally {
    private var first: Float? = null
    private var last = 0f
    private var broken = false

    fun add(total: Float) {
        if (broken) return
        if (first == null) {
            first = total
            last = total
        } else if (total < last) {
            broken = true
        } else {
            last = total
        }
    }

    /** Steps since the first reading, or null if there is none or it cannot be trusted. */
    fun steps(): Long? {
        val start = first ?: return null
        return if (broken) null else (last - start).toLong()
    }
}

fun buildSensorStepsJson(steps: Long): String = "{\"steps\":$steps}"
