package dev.stridelog.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class UploadsTest {
    @Test
    fun successStatusesAreOk() {
        assertEquals(UploadOutcome.OK, classifyStatus(200))
        assertEquals(UploadOutcome.OK, classifyStatus(201))
    }

    @Test
    fun onlyTemporaryProblemsAreRetried() {
        for (code in listOf(408, 425, 429, 500, 502, 503)) {
            assertEquals("status $code", UploadOutcome.RETRY, classifyStatus(code))
        }
        for (code in listOf(400, 409, 413, 422)) {
            assertEquals("status $code", UploadOutcome.REJECTED, classifyStatus(code))
        }
    }

    @Test
    fun authAndMissingActivityAreTheirOwnCases() {
        assertEquals(UploadOutcome.AUTH, classifyStatus(401))
        assertEquals(UploadOutcome.AUTH, classifyStatus(403))
        assertEquals(UploadOutcome.NOT_FOUND, classifyStatus(404))
    }

    @Test
    fun serverAddressMustBeHttps() {
        assertEquals("https://example.pythonanywhere.com", cleanServerUrl(" https://example.pythonanywhere.com/ "))
        assertNull(cleanServerUrl("http://example.pythonanywhere.com"))
        assertNull(cleanServerUrl("example.pythonanywhere.com"))
        assertNull(cleanServerUrl("https://"))
        assertNull(cleanServerUrl("https://user:pass@example.com"))
        assertNull(cleanServerUrl("https://example.com?x=1"))
        assertNull(cleanServerUrl("https://exa mple.com"))
        assertNull(cleanServerUrl(""))
    }

    @Test
    fun tokenShapeIsChecked() {
        assertTrue(looksLikeToken("sl_abcdefghijkl"))
        assertFalse(looksLikeToken("abcdefghijkl"))
        assertFalse(looksLikeToken("sl_short"))
        assertFalse(looksLikeToken("sl_abc def ghij"))
    }

    @Test
    fun jsonStringsAreEscaped() {
        assertEquals("\"a\\\"b\\\\c\\nd\"", jsonString("a\"b\\c\nd"))
        assertEquals("\"\\u0001\"", jsonString("\u0001"))
        assertEquals("\"\uD83D\uDEB6\"", jsonString("\uD83D\uDEB6"))
        assertEquals("\"Walk\uFFFD\"", jsonString("Walk\uD800"))
    }

    @Test
    fun activityJsonCarriesTheClientId() {
        val json = buildActivityJson("Walk 4 Dec", ActivityType.CYCLE, "3f2b8c1e-6a0d-4b7e-9c55-0d1f2a3b4c5d")
        assertEquals(
            "{\"name\":\"Walk 4 Dec\",\"type\":\"cycle\",\"client_id\":\"3f2b8c1e-6a0d-4b7e-9c55-0d1f2a3b4c5d\"}",
            json,
        )
    }

    @Test
    fun pointsJsonMatchesTheServerFormat() {
        val full = TrackPoint(1_796_310_000_500L, 51.3190123, -0.5590456, 61.256, 4.5f)
        val bare = TrackPoint(1_796_310_001_500L, 51.3, -0.5, null, null)
        assertEquals(
            "{\"points\":[" +
                "{\"lat\":51.3190123,\"lon\":-0.5590456,\"time\":\"2026-12-03T15:00:00.500Z\"," +
                "\"elevation\":61.26,\"accuracy\":4.50}," +
                "{\"lat\":51.3000000,\"lon\":-0.5000000,\"time\":\"2026-12-03T15:00:01.500Z\"}" +
                "]}",
            buildPointsJson(listOf(full, bare)),
        )
    }

    @Test
    fun activityIdIsReadFromTheReply() {
        assertEquals(12L, parseActivityId("{\"id\": 12, \"name\": \"Walk\"}"))
        assertEquals(7L, parseActivityId("{\"id\":7}"))
        assertNull(parseActivityId("{\"error\":\"nope\"}"))
        assertNull(parseActivityId(""))
    }

    @Test
    fun serverErrorMessageIsReadWhenPresent() {
        assertEquals("steps must be a whole number", parseErrorMessage("{\"error\":\"steps must be a whole number\"}"))
        assertNull(parseErrorMessage("<html>Bad gateway</html>"))
    }

    @Test
    fun failureTextsAreShortAndUseful() {
        assertTrue(describeFailure(UploadOutcome.AUTH, null).contains("token"))
        assertTrue(describeFailure(UploadOutcome.REJECTED, "bad point").endsWith("bad point"))
        assertEquals("The server rejected it.", describeFailure(UploadOutcome.REJECTED, null))
    }
}
