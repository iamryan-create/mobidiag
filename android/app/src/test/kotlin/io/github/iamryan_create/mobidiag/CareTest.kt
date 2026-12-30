package io.github.iamryan_create.mobidiag

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs

class CareTest {
    private val now = 1_800_000_000_000L
    private val minute = 60_000L

    @Test fun theSpeakerRestsAfterEachTime() {
        assertEquals(0L, Care.rest(emptyList(), now))
        assertEquals(Care.PAUSE, Care.rest(listOf(now), now))
        assertEquals(minute, Care.rest(listOf(now - minute), now))
        assertEquals(0L, Care.rest(listOf(now - 2 * minute), now))
    }

    @Test fun threeTimesInAnHourAtMost() {
        val runs = listOf(now - 20 * minute, now - 10 * minute, now - 5 * minute)
        assertEquals(40 * minute, Care.rest(runs, now))
        assertEquals(0L, Care.rest(runs, now + 40 * minute + 1))
        // A clock that was set back must not lock it for days.
        assertEquals(0L, Care.rest(runs.map { it + 90 * 24 * 60 * minute }, now))
    }

    private fun samples(dirt: Care.Dirt): ShortArray {
        val sound = Care.Sound(dirt)
        val all = ArrayList<Short>()
        val block = ShortArray(Care.RATE / 20)
        while (sound.fill(block)) block.forEach { all += it }
        return all.toShortArray()
    }

    @Test fun theSoundIsLowLoudAndHasPauses() {
        val water = samples(Care.Dirt.Water)
        assertEquals(Care.SECONDS * Care.RATE, water.size)
        val second = water.copyOfRange(Care.RATE, 2 * Care.RATE)
        assertEquals(165.0, second.toList().zipWithNext().count { (a, b) -> a < 0 && b >= 0 }.toDouble(), 1.0)
        assertTrue(second.maxOf { abs(it.toInt()) } in 19_000..19_700)
        assertTrue("the fourth second is silent", water.copyOfRange(3 * Care.RATE + 1, 4 * Care.RATE).all { it.toInt() == 0 })
        // Nothing clicks: it begins, ends and goes on without a jump.
        for (dirt in Care.Dirt.entries) assertTrue(samples(dirt).toList().zipWithNext().all { (a, b) -> abs(a - b) < 2600 })
    }
}
