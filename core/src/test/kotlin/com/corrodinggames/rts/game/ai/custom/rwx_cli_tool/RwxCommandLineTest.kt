package com.corrodinggames.rts.game.ai.custom.rwx_cli_tool

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

/** Plain-text command line parsing: quotes must group values, not become part of them. */
class RwxCommandLineTest {
    @Test
    fun `double quotes keep a map name together`() {
        assertEquals(
            listOf("rwx-battleroom-select-map", "--name", "Lake (2p)"),
            RwxCommandLine.split("""rwx-battleroom-select-map --name "Lake (2p)""""),
        )
    }

    @Test
    fun `single quotes and empty values work`() {
        assertEquals(
            listOf("cmd", "--name", "Two Sides (8p)", "--note", ""),
            RwxCommandLine.split("cmd --name 'Two Sides (8p)' --note \"\""),
        )
    }

    @Test
    fun `backslash escapes a quote`() {
        assertEquals(
            listOf("cmd", "--name", "a\"b"),
            RwxCommandLine.split("""cmd --name "a\"b""""),
        )
    }

    @Test
    fun `plain whitespace still splits`() {
        assertEquals(listOf("cmd", "a", "b"), RwxCommandLine.split("  cmd\ta  b  "))
    }

    @Test
    fun `unterminated quote is rejected`() {
        assertFailsWith<IllegalArgumentException> { RwxCommandLine.split("cmd --name \"Lake") }
    }

    @Test
    fun `a plain line is one segment`() {
        val segments = RwxCommandLine.segments("rwx-ping")
        assertEquals(1, segments.size)
        assertEquals("rwx-ping", segments[0].text)
        assertEquals(RwxCommandLine.Operator.NONE, segments[0].operator)
    }

    @Test
    fun `and chains two commands`() {
        val segments = RwxCommandLine.segments("rwx-ping && rwx-ping")
        assertEquals(listOf("rwx-ping", "rwx-ping"), segments.map { it.text })
        assertEquals(
            listOf(RwxCommandLine.Operator.NONE, RwxCommandLine.Operator.AND),
            segments.map { it.operator },
        )
    }

    @Test
    fun `settle uses its default cap or an explicit one`() {
        val byDefault = RwxCommandLine.segments("a &&& b")
        assertEquals(RwxCommandLine.Operator.SETTLE, byDefault[1].operator)
        assertEquals(RwxCommandLine.DEFAULT_SETTLE_MILLIS, byDefault[1].settleMillis)
        assertEquals(3000, RwxCommandLine.segments("a &&&3000 b")[1].settleMillis)
        assertEquals(
            RwxCommandLine.MAX_SETTLE_MILLIS,
            RwxCommandLine.segments("a &&&999999 b")[1].settleMillis,
        )
    }

    @Test
    fun `operators inside quotes are literal`() {
        val segments = RwxCommandLine.segments("""rwx-battleroom-chat "a && b"""")
        assertEquals(1, segments.size)
        assertEquals(
            listOf("rwx-battleroom-chat", "a && b"),
            RwxCommandLine.split(segments[0].text),
        )
    }

    @Test
    fun `a comment is dropped but a mid-word hash stays`() {
        assertEquals(2, RwxCommandLine.segments("rwx-ping && rwx-ping # trailing note").size)
        assertEquals(
            "rwx-battleroom-chat hello#world",
            RwxCommandLine.segments("rwx-battleroom-chat hello#world")[0].text,
        )
    }

    @Test
    fun `dangling and empty operators are rejected`() {
        assertFailsWith<IllegalArgumentException> { RwxCommandLine.segments("a &&") }
        assertFailsWith<IllegalArgumentException> { RwxCommandLine.segments("a && && b") }
    }
}
