package evaluate.utils

import com.corrodinggames.rts.game.GameLogic
import com.corrodinggames.rts.game.PlayerTeam
import com.corrodinggames.rts.game.GameTeam
import com.corrodinggames.rts.game.map.TileMap
import com.corrodinggames.rts.game.units.BaseUnit
import com.corrodinggames.rts.game.units.UnitTypeEnum
import com.corrodinggames.rts.game.units.land.Artillery
import com.corrodinggames.rts.game.units.management.UnitSpatialIndex
import com.corrodinggames.rts.gameFramework.*
import com.corrodinggames.rts.gameFramework.network.NetworkEngine
import kotlinx.serialization.json.*
import java.nio.file.Files
import java.nio.file.Path
import kotlin.test.*

class EngineEvidenceTest {
    private class FixtureUnit : Artillery(true) { override fun isVisibleToTeam(team: PlayerTeam?) = true }
    private class FixtureBuilder : Artillery(true) {
        override fun getUnitType() = UnitTypeEnum.builder
        override fun isVisibleToTeam(team: PlayerTeam?) = true
    }
    private fun withEvidence(
        label: String? = null,
        configure: (GameEngine) -> Unit = {},
        block: (GameEngine, PlayerTeam, Path) -> Unit,
    ) {
        val root = generateSequence(Path.of("").toAbsolutePath()) { it.parent }.first { Files.exists(it.resolve("settings.gradle.kts")) }
        val tmp = Files.createTempDirectory(Files.createDirectories(root.resolve("agent-tmp")), "engine-evidence-test-")
        val engine = GameEngine.getInstance() ?: GameLogic()
        val oldTeam = engine.playerTeam; val oldSlot = PlayerTeam.k(0); val oldMap = engine.tileMap
        val oldReplay = engine.replayEngine; val oldIndex = engine.unitSpatialIndex
        val oldNetwork = engine.networkEngine
        val oldTime = engine.gameTimeMillis; val oldTick = engine.currentTick
        val oldLoaded = engine.hasLoadedLevel; val oldStopped = engine.isStopped; val oldBackground = engine.isMenuBackgroundMap
        val oldPath = engine.currentMapPath
        val oldTypes = UnitTypeEnum.ae
        EngineEvidence.close("test_setup")
        try {
            engine.tileMap = TileMap(); engine.replayEngine = ReplayEngine(); engine.unitSpatialIndex = UnitSpatialIndex()
            engine.networkEngine = NetworkEngine()
            engine.hasLoadedLevel = true; engine.isStopped = false; engine.isMenuBackgroundMap = false
            engine.currentMapPath = "maps/skirmish/Test.tmx"; engine.gameTimeMillis = 0; engine.currentTick = 0
            UnitTypeEnum.ae = arrayListOf()
            val team = GameTeam(0).apply { credits = 1000.0 }
            engine.playerTeam = team
            System.setProperty("rwx.evaluate.dir", tmp.toString()); System.setProperty("rwx.evaluate.team", "0")
            if (label != null) System.setProperty("rwx.evaluate.label", label)
            configure(engine)
            EngineEvidence.beforeTick()
            block(engine, team, tmp)
        } finally {
            EngineEvidence.close("test_end"); System.clearProperty("rwx.evaluate.dir"); System.clearProperty("rwx.evaluate.team")
            System.clearProperty("rwx.evaluate.label")
            engine.playerTeam = oldTeam; engine.tileMap = oldMap; engine.replayEngine = oldReplay; engine.unitSpatialIndex = oldIndex
            engine.networkEngine = oldNetwork
            engine.gameTimeMillis = oldTime; engine.currentTick = oldTick; engine.currentMapPath = oldPath
            engine.hasLoadedLevel = oldLoaded; engine.isStopped = oldStopped; engine.isMenuBackgroundMap = oldBackground
            UnitTypeEnum.ae = oldTypes
            PlayerTeam.k(0)?.removeFromTeamRegistry(); oldSlot?.let { it.c(-3, false); it.setTeamId(0) }
            check(tmp.toRealPath().startsWith(root.resolve("agent-tmp").toRealPath()))
            Files.walk(tmp).use { it.sorted(Comparator.reverseOrder()).forEach(Files::deleteIfExists) }
        }
    }
    private fun rows(directory: Path): List<JsonObject> {
        EngineEvidence.close("test_end")
        val file = Files.walk(directory).use { it.filter { p -> p.fileName.toString() == "telemetry.jsonl" }.findFirst().orElseThrow() }
        return Files.readAllLines(file).map { Json.parseToJsonElement(it).jsonObject }
    }
    private fun register(team: PlayerTeam, id: Long) = FixtureUnit().apply {
        objectId = id; this.team = team; buildProgress = 1f; currentHealth = 100f
        GameObject.fastGameObjectList.add(this); BaseUnit.bE.add(this); EngineEvidence.observeObject(this)
    }
    private fun unregister(unit: BaseUnit) { GameObject.fastGameObjectList.remove(unit); BaseUnit.bE.remove(unit) }

    @Test fun `idle proof observes unchanged ticks and retains temporary budget and action failures`() = withEvidence { engine, team, tmp ->
        val unit = register(team, 980)
        try {
            val collector = EngineEvidence::class.java.getDeclaredField("current").apply { isAccessible = true }.get(null)
            @Suppress("UNCHECKED_CAST")
            val idles = EngineEvidence::class.java.getDeclaredField("idles").apply { isAccessible = true }.get(collector) as MutableMap<Long, Any>
            idles.clear()
            val track = EngineEvidence::class.java.getDeclaredMethod("trackIdle", BaseUnit::class.java, Map::class.java).apply { isAccessible = true }
            fun state(idle: Boolean, available: Boolean = true, cap: Int = 10) = mapOf(
                "workIdle" to idle, "capRemaining" to cap, "repairable" to listOf(42L),
                "actions" to mapOf("tank" to mapOf("kind" to "produce", "cost" to 1000, "available" to available, "affordable" to available)),
                "queue" to if (idle) emptyList<Any>() else listOf(mapOf("kind" to "produce", "action" to "tank", "count" to 2)))
            team.credits = 5000.0
            track.invoke(collector, unit, state(true))
            engine.currentTick = 1; engine.gameTimeMillis = 1000; team.credits = 10.0
            track.invoke(collector, unit, state(true, false, 1))
            engine.currentTick = 2; engine.gameTimeMillis = 2000; team.credits = 5000.0
            track.invoke(collector, unit, state(true))
            engine.currentTick = 3; engine.gameTimeMillis = 3000
            track.invoke(collector, unit, state(false))
            val pair = rows(tmp).first { it["kind"]!!.jsonPrimitive.content == "idle" && it["unitId"]!!.jsonPrimitive.long == 980L }
            val proof = pair["feasibility"]!!.jsonObject
            assertTrue(proof["complete"]!!.jsonPrimitive.boolean)
            assertEquals(10.0, proof["minFunds"]!!.jsonPrimitive.double)
            assertEquals(1, proof["minCap"]!!.jsonPrimitive.int)
            assertTrue(proof["actions"]!!.jsonObject.isEmpty())
            assertEquals("tank", pair["closeAction"]!!.jsonPrimitive.content)
            assertEquals(2, pair["closeQueue"]!!.jsonArray[0].jsonObject["count"]!!.jsonPrimitive.int)
        } finally { unregister(unit) }
    }

    @Test fun `damage evidence carries actual HP loss and does not count shields or overkill`() = withEvidence { _, team, tmp ->
        val victim = register(team, 981); val attacker = register(team, 982)
        try {
            victim.maxHealth = 100f; victim.currentHealth = 40f
            GameStatistics.f.damaged(victim, attacker, 100f)
            GameStatistics.f.damaged(victim, attacker, 40f)
            victim.currentHealth = -100f
            GameStatistics.f.damaged(victim, attacker, 40f)
            val damage = rows(tmp).filter { it["kind"]!!.jsonPrimitive.content == "damage" }
            assertEquals(listOf(60.0, 0.0, 40.0), damage.map { it["hpLoss"]!!.jsonPrimitive.double })
            assertEquals(100.0, damage[0]["victim"]!!.jsonObject["maxHp"]!!.jsonPrimitive.double)
        } finally { unregister(victim); unregister(attacker) }
    }

    @Test fun `damage hook carries actual shield loss into telemetry`() = withEvidence { _, team, tmp ->
        val victim = register(team, 983); val attacker = register(team, 984)
        try {
            victim.maxHealth = 100f; victim.currentHealth = 100f
            victim.unitEnergyMax = 50f; victim.shield = 50f; victim.energy = 0f
            victim.applyDamage(attacker, 20f, null)
            val damage = rows(tmp).single { it["kind"]!!.jsonPrimitive.content == "damage" }
            assertEquals(0.0, damage["hpLoss"]!!.jsonPrimitive.double)
            assertEquals(20.0, damage["shieldLoss"]!!.jsonPrimitive.double)
            assertEquals(30f, victim.shield)
        } finally { unregister(victim); unregister(attacker) }
    }

    @Test fun `initial builder snapshot may read the transactional registry without stopping collection`() = withEvidence { engine, team, tmp ->
        EngineEvidence.close("new_fixture")
        val previous = Files.list(tmp).use { it.toList().toSet() }
        val builder = FixtureBuilder().apply { objectId = 950; this.team = team; buildProgress = 1f; lastWeaponFireMillis = -10_000 }
        val other = FixtureUnit().apply { objectId = 951; this.team = team; buildProgress = 1f }
        val global = BaseUnit.getGlobalUnitList()
        global.add(builder); global.add(other)
        try {
            EngineEvidence.beforeTick()
            engine.gameTimeMillis = 1000
            EngineEvidence.afterTick()
            val capture = Files.list(tmp).use { paths -> paths.filter { it !in previous }.findFirst().orElseThrow() }
            val data = rows(capture)
            val ids = data.filter { it["kind"]!!.jsonPrimitive.content == "unit" }
                .map { it["unit"]!!.jsonObject["id"]!!.jsonPrimitive.long }
            assertTrue(950L in ids && 951L in ids, ids.toString())
            assertTrue(data.any { it["unit"]?.jsonObject?.get("id")?.jsonPrimitive?.long == 950L && "repairable" in it["unit"]!!.jsonObject })
            assertTrue(data.any { it["kind"]!!.jsonPrimitive.content == "economy" && it["sampleMs"]!!.jsonPrimitive.int == 1000 })
        } finally {
            global.remove(builder); global.remove(other)
        }
    }

    @Test fun `economy samples fixed seconds once through pause and flushes partial minute`() = withEvidence { engine, team, tmp ->
        repeat(5) { EngineEvidence.afterTick() }
        for (second in 1..60) {
            engine.gameTimeMillis = second * 1000; engine.currentTick++
            team.credits = 1000.0 + second / 2.0; EngineEvidence.afterTick()
        }
        val samples = rows(tmp).filter { it["kind"]!!.jsonPrimitive.content == "economy" }
        assertEquals(61, samples.size)
        assertEquals(60_000, samples.last()["sampleMs"]!!.jsonPrimitive.int)
        val file = Files.walk(tmp).use { it.filter { p -> p.fileName.toString() == "economy.log" }.findFirst().orElseThrow() }
        val lines = Files.readAllLines(file)
        assertEquals(listOf(60, 1), lines.map { it.split(',').size })
        assertTrue(lines[0].startsWith("1000(+"))
    }
    @Test fun `large simulation time jumps report sampling gaps instead of fabricating past values`() = withEvidence { engine, _, tmp ->
        engine.gameTimeMillis = 5000; EngineEvidence.afterTick()
        val data = rows(tmp)
        assertEquals(2, data.count { it["kind"]!!.jsonPrimitive.content == "economy" })
        assertTrue(data.any { it["kind"]!!.jsonPrimitive.content == "sampling_gap" })
    }
    @Test fun `socket receipt freezes dead and missing references and retains parameters`() = withEvidence { engine, team, tmp ->
        val unit = register(team, 901).apply { isDead = true }
        try {
            engine.gameTimeMillis = 1234
            EngineEvidence.beginRequest("rwx-game-order-attack", listOf("--units", "901,902", "--target", "903"))
            EngineEvidence.endRequest("error: no controllable unit")
            val command = rows(tmp).single { it["kind"]!!.jsonPrimitive.content == "command" }
            assertEquals(1234, command["timeMs"]!!.jsonPrimitive.int)
            val refs = command["refs"]!!.jsonArray.map { it.jsonObject }
            assertEquals(listOf("dead", "missing", "missing"), refs.map { it["status"]!!.jsonPrimitive.content })
            assertEquals("target", refs.last()["role"]!!.jsonPrimitive.content)
        } finally { unregister(unit) }
    }
    @Test fun `request context crosses game-thread handoff and native changes are linked`() = withEvidence { engine, team, tmp ->
        val unit = register(team, 911)
        try {
            engine.gameTimeMillis = 3000
            val request = EngineEvidence.beginRequest("rwx-game-order-move", listOf("--units", "911", "--x", "50", "--y", "90"))
            val work = EngineEvidence.propagate(java.util.concurrent.Callable {
                EngineEvidence.intent(listOf(911L), null, "move", 50f, 90f)
                val command = Command(CommandController()).apply { this.team = team }
                EngineEvidence.tag(command, "MANUAL")
                val before = EngineEvidence.beforeCommand(command, listOf(911L))
                unit.appendMoveWaypoint(50f, 90f)
                EngineEvidence.afterCommand(command, before)
            })
            val worker = Thread { work.call() }; worker.start(); worker.join()
            EngineEvidence.endRequest("accepted move")
            val applied = rows(tmp).single { it["kind"]!!.jsonPrimitive.content == "native" && it["phase"]!!.jsonPrimitive.content == "after" }
            assertEquals(request!!.id(), applied["commandId"]!!.jsonPrimitive.content)
            assertTrue(applied["results"]!!.jsonArray.single().jsonObject["applied"]!!.jsonPrimitive.boolean)
            assertEquals("agent", applied["source"]!!.jsonPrimitive.content)
        } finally { unregister(unit) }
    }
    @Test fun `builder argument is captured as a controlled reference at receipt time`() = withEvidence { engine, team, tmp ->
        // B-81: order-build names its object with --builder, so a request against a dead builder has to
        // keep that object's lifecycle evidence instead of looking like a request with no objects.
        val builder = register(team, 218).apply { posX = 1130f; posY = 2250f }
        try {
            engine.gameTimeMillis = 443904
            GameStatistics.f.removed(builder, null)
            builder.isDead = true
            engine.gameTimeMillis = 450144
            EngineEvidence.beginRequest("rwx-game-order-build",
                listOf("--builder", "218", "--type", "landFactory", "--x", "1130", "--y", "2250", "--auto-place"))
            EngineEvidence.endRequest("error: No controllable unit remains; skipped dead/missing ids: 218")
            val command = rows(tmp).single { it["kind"]!!.jsonPrimitive.content == "command" }
            assertEquals(0, command["units"]!!.jsonArray.size)
            assertEquals(listOf(218L), command["builders"]!!.jsonArray.map { it.jsonPrimitive.long })
            val ref = command["refs"]!!.jsonArray.single().jsonObject
            assertEquals(218L, ref["id"]!!.jsonPrimitive.long)
            assertEquals("controlled", ref["role"]!!.jsonPrimitive.content)
            assertEquals("dead", ref["status"]!!.jsonPrimitive.content)
            assertEquals(443904L, ref["deathTimeMs"]!!.jsonPrimitive.long)
            assertTrue(ref["atReceipt"]!!.jsonPrimitive.boolean)
            assertTrue(ref["eligibleKnown"]!!.jsonPrimitive.boolean)
            val result = rows(tmp).single { it["kind"]!!.jsonPrimitive.content == "result" }
            assertFalse(result["accepted"]!!.jsonPrimitive.boolean)
        } finally { unregister(builder) }
    }
    @Test fun `death observations are deduplicated before engine removal changes positions`() = withEvidence { engine, team, tmp ->
        val unit = register(team, 921).apply { posX = 123f }
        try {
            engine.gameTimeMillis = 1000
            GameStatistics.f.removed(unit, null); GameStatistics.f.removed(unit, null)
            unit.posX = 999f; unit.isDead = true
            val death = rows(tmp).single { it["kind"]!!.jsonPrimitive.content == "death" }
            assertEquals(123f, death["unit"]!!.jsonObject["x"]!!.jsonPrimitive.float)
            assertFalse(death["unit"]!!.jsonObject["alive"]!!.jsonPrimitive.boolean)
        } finally { unregister(unit) }
    }
    @Test fun `new matches receive independent evidence and economy files`() = withEvidence { engine, _, tmp ->
        engine.gameTimeMillis = 2000; EngineEvidence.afterTick(); EngineEvidence.close("match_end")
        engine.tileMap = TileMap(); engine.gameTimeMillis = 0; engine.currentTick = 0; EngineEvidence.beforeTick()
        EngineEvidence.close("match_end")
        val economies = Files.walk(tmp).use { it.filter { p -> p.fileName.toString() == "economy.log" }.toList() }
        assertEquals(2, economies.size)
        assertTrue(economies.all { Files.readString(it).isNotBlank() })
    }
    private fun evidenceDir(tmp: Path) =
        Files.list(tmp).use { it.filter { p -> Files.isDirectory(p) }.findFirst().orElseThrow() }.fileName.toString()

    @Test fun `evidence directories are named after the wall clock so a match stays identifiable`() = withEvidence { _, _, tmp ->
        // The ordinal alone ("match-001-team0") is a JVM-wide counter, so it cannot say which match a
        // directory belongs to once several launches have shared one parent directory.
        val name = evidenceDir(tmp)
        assertTrue(Regex("""match-\d{3}-\d{8}-\d{6}-team0""").matches(name), name)
        val meta = rows(tmp).first()
        assertTrue(meta["startedAt"]!!.jsonPrimitive.content.startsWith("20"), meta["startedAt"].toString())
        assertTrue(meta["label"] is JsonNull, meta["label"].toString())
    }
    @Test fun `an explicit label is sanitised into the directory name and recorded in the meta row`() =
        withEvidence("CASE4 retreat/run #2") { _, _, tmp ->
            val name = evidenceDir(tmp)
            assertTrue(Regex("""match-\d{3}-\d{8}-\d{6}-team0-CASE4-retreat-run-2""").matches(name), name)
            assertEquals("CASE4-retreat-run-2", rows(tmp).first()["label"]!!.jsonPrimitive.content)
        }
    @Test fun `a recording replay name labels the directory so a listing says which match it is`() {
        // `rwx-battleroom-start --record` names the replay when the map loads, before the first tick,
        // so it is already known here. Without a label the directory name is only a JVM-wide ordinal.
        val replay = "[local] Ice Island (2p) [v1.15] (3 11月 2026 09.32.06)_dsh4.1_tool3_vsHard_重坦.replay"
        withEvidence(configure = { engine ->
            ReplayEngine::class.java.getDeclaredField("replayFilePath").apply { isAccessible = true }
                .set(engine.replayEngine, replay)
        }) { _, _, tmp ->
            val name = evidenceDir(tmp)
            assertTrue(Regex("""match-\d{3}-\d{8}-\d{6}-team0-Ice-Island-2p-3-11-2026-09\.32\.06-dsh4\.1_tool3_vsHard""")
                .matches(name), name)
            val meta = rows(tmp).first()
            assertEquals("Ice-Island-2p-3-11-2026-09.32.06-dsh4.1_tool3_vsHard",
                meta["label"]!!.jsonPrimitive.content)
            assertEquals("Ice Island (2p) (3 11月 2026 09.32.06)_dsh4.1_tool3_vsHard_重坦",
                meta["replay"]!!.jsonPrimitive.content)
            assertEquals("1.15", meta["gameVersion"]!!.jsonPrimitive.content)
        }
    }
}
