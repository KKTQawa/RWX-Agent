package com.corrodinggames.rts.game.ai.strategy

import com.corrodinggames.rts.game.ai.custom.rl.AiRlConfig
import com.corrodinggames.rts.game.units.UnitType
import com.corrodinggames.rts.game.units.UnitTypeEnum
import com.corrodinggames.rts.game.units.custom.CustomUnitConfig
import com.corrodinggames.rts.game.GameLogic
import com.corrodinggames.rts.gameFramework.GameEngine
import kotlin.test.*

/**
 * 锁定 [AiBuildingScoreTable] 的默认值 = 原版 `BaseZone.getBestBuildingToBuild` 的字面量。
 * 期望值按原版源码手算，不复制实现，改表时这里会先炸。
 */
class AiBuildingScoreTableTest {

    @Test
    fun `fabricator tuning keeps the ini result at defaults and changes only the selected policy`() {
        GameEngine.getInstance() ?: GameLogic()
        val type = CustomUnitConfig().apply {
            buildPriority = 0.03f
            nonInBaseExtraPriority = 0.04f
            nonGlobalExtraPriority = 0.10f
            maxEachBase = 1
            maxGlobal = 5
        }
        val overrides = CustomUnitConfig.unitTypeOverrides
        val previous = overrides.put(UnitTypeEnum.fabricator, type)
        try {
            val config = AiRlConfig.fromDocument(mapOf(
                "schema" to "rwx-rl-ai-v4",
                "fabricator" to emptyMap<String, Int>(),
                "buildingScore" to mapOf("fabricatorFirst" to 0.10, "fabricatorNext" to 0.03),
                "reference" to mapOf("fabricatorClusterAttempts" to 0),
                "overrides" to mapOf("fabricatorSurplus" to true),
            ))
            assertFalse(config.fabricatorSurplus)
            val state = AiBuildingScoreTable.Env().apply { fabricatorTuning = config.fabricatorTuning }
            val table = config.buildingScoreTable()!!
            val excluded = AiBuildingScoreTable.EXCLUDED
            val ini = RwxFabricatorTuning.ORIGINAL
            assertEquals(ini.scoreCustomBuilding(type, 0, 0, excluded) { true }, table.score(state, type, true, 0, 0, 0))
            assertEquals(excluded, table.score(state, type, true, 1, 1, 0))
            assertEquals(excluded, table.score(state, type, true, 0, 5, 0))
            assertNull(config.fabricatorTuning.clusterType(type, 0, config.originalTuning.v4()))

            state.fabricatorTuning = RwxFabricatorTuning(0.19f, 0.145f, 4, 3, 8)
            assertEquals(0.145f, table.score(state, type, true, 1, 5, 0))
            assertEquals(excluded, table.score(state, type, true, 3, 5, 0))
            assertEquals(excluded, table.score(state, type, true, 1, 8, 0))
            assertEquals(type, state.fabricatorTuning.clusterType(type, 3, config.originalTuning.v4()))
            assertNull(state.fabricatorTuning.clusterType(type, 4, config.originalTuning.v4()))
            assertEquals(excluded, ini.scoreCustomBuilding(type, 1, 5, excluded) { true })
        } finally {
            if (previous == null) overrides.remove(UnitTypeEnum.fabricator)
            else overrides[UnitTypeEnum.fabricator] = previous
        }
    }

    @Test
    fun `surplus reuses existing scores for the replacement fabricator`() {
        GameEngine.getInstance() ?: GameLogic()
        val type = CustomUnitConfig().apply {
            name = "fabricatorT1"
            maxEachBase = 1
            maxGlobal = 5
        }
        val overrides = CustomUnitConfig.unitTypeOverrides
        val previous = overrides.put(UnitTypeEnum.fabricator, type)
        try {
            val table = AiBuildingScoreTable().applyValues(
                mapOf("fabricatorFirst" to 0.17f, "fabricatorNext" to 0.17f, "experimentalFirst" to 0.095f)
            )
            val state = AiBuildingScoreTable.Env().apply {
                tick = AiBuildingScoreTable.FABRICATOR_SURPLUS_START_TICK
                credits = 3400.0
                hardOrAbove = true
            }
            fun score(count: Int) = table.score(state, type, true, count, 5, 0)
            assertEquals(AiBuildingScoreTable.EXCLUDED, score(1))
            table.enableFabricatorSurplus(7)
            assertEquals(0.17f, score(1))
            assertEquals(AiBuildingScoreTable.EXCLUDED, score(7))
            val clamped = AiRlConfig.fromDocument(mapOf(
                "schema" to "rwx-rl-ai-v4",
                "overrides" to mapOf("fabricatorSurplus" to true),
                "reference" to mapOf("placementAttempts" to 5, "fabricatorClusterAttempts" to 20),
                "buildingScore" to mapOf("fabricatorFirst" to 0.17, "fabricatorNext" to 0.17),
            )).buildingScoreTable()!!
            assertEquals(0.17f, clamped.score(state, type, true, 3, 5, 0))
            assertEquals(AiBuildingScoreTable.EXCLUDED, clamped.score(state, type, true, 4, 5, 0))
            state.credits = 3399.0
            assertEquals(AiBuildingScoreTable.EXCLUDED, score(1))
            state.credits = 16_000.0
            assertEquals(0.09f, score(1), 0.00001f)
            state.tick--
            assertEquals(AiBuildingScoreTable.EXCLUDED, score(1))
        } finally {
            if (previous == null) overrides.remove(UnitTypeEnum.fabricator)
            else overrides[UnitTypeEnum.fabricator] = previous
        }
    }

    private fun env(
        credits: Double = 0.0,
        wideAntiAir: Boolean = false,
        hard: Boolean = false,
        pathing: Boolean = false,
        nukes: Boolean = true,
        resource: Boolean = false,
    ): AiBuildingScoreTable.Env {
        val env = AiBuildingScoreTable.Env()
        env.credits = credits
        env.wideAntiAir = wideAntiAir
        env.hardOrAbove = hard
        env.pathfindingOverloaded = pathing
        env.nukesAllowed = nukes
        env.resourceProbe = AiBuildingScoreTable.ResourceProbe { resource }
        return env
    }

    private fun score(env: AiBuildingScoreTable.Env, type: UnitType, count: Int, assign: Int, air: Int = 5) =
        AiBuildingScoreTable().score(env, type, false, count, assign, air)

    @Test
    fun `table is opt in and defaults to the original numbers`() {
        val table = AiBuildingScoreTable()
        assertFalse(table.isEnabled())
        assertTrue(AiBuildingScoreTable.TurretHeavy().isEnabled())
    }

    @Test
    fun landFactory() {
        assertEquals(0.80f, score(env(), UnitTypeEnum.landFactory, 0, 0), 1e-6f)
        assertEquals(0.46f / (2 + 1 * 2), score(env(), UnitTypeEnum.landFactory, 1, 2), 1e-6f)
        // assign>=5 且已有空军时不再加陆工厂
        assertEquals(-2.0f, score(env(), UnitTypeEnum.landFactory, 1, 5), 1e-6f)
        // ...但没有空军产出能力时守卫放行
        assertEquals(0.46f / (5 + 1 * 2), score(env(), UnitTypeEnum.landFactory, 1, 5, air = 0), 1e-6f)
    }

    @Test
    fun airFactory() {
        assertEquals(0.48f, score(env(), UnitTypeEnum.airFactory, 0, 0), 1e-6f)
        assertEquals(0.29f / (1 + 1), score(env(), UnitTypeEnum.airFactory, 1, 1), 1e-6f)
        assertEquals(-2.0f, score(env(), UnitTypeEnum.airFactory, 2, 1), 1e-6f)
    }

    @Test
    fun seaFactoryNeedsPathfindingOverload() {
        assertEquals(-2.0f, score(env(), UnitTypeEnum.seaFactory, 0, 0), 1e-6f)
        assertEquals(0.30f, score(env(pathing = true), UnitTypeEnum.seaFactory, 0, 0), 1e-6f)
    }

    @Test
    fun turretTiers() {
        assertEquals(0.47f, score(env(), UnitTypeEnum.turret, 0, 0), 1e-6f)
        assertEquals(0.35f, score(env(), UnitTypeEnum.turret, 1, 0), 1e-6f)
        assertEquals(0.025f / 3, score(env(), UnitTypeEnum.turret, 3, 0), 1e-6f)
        assertEquals(-2.0f, score(env(), UnitTypeEnum.turret, 4, 0), 1e-6f)
    }

    @Test
    fun oneOffBuildings() {
        assertEquals(0.018f, score(env(), UnitTypeEnum.laserDefence, 0, 0), 1e-6f)
        assertEquals(-2.0f, score(env(), UnitTypeEnum.laserDefence, 1, 0), 1e-6f)
        assertEquals(0.02f, score(env(), UnitTypeEnum.repairbay, 0, 0), 1e-6f)
    }

    @Test
    fun antiAirSkipsWithoutTheWideGateAndAllowsFourWithIt() {
        assertEquals(0.42f, score(env(), UnitTypeEnum.antiAirTurret, 0, 0), 1e-6f)
        assertEquals(0.30f / 2, score(env(), UnitTypeEnum.antiAirTurret, 2, 0), 1e-6f)
        assertEquals(0.02f / 3, score(env(), UnitTypeEnum.antiAirTurret, 3, 0), 1e-6f)
        assertEquals(-2.0f, score(env(), UnitTypeEnum.antiAirTurret, 4, 0), 1e-6f)
        assertEquals(0.30f / 3, score(env(wideAntiAir = true), UnitTypeEnum.antiAirTurret, 3, 0), 1e-6f)
        assertEquals(-2.0f, score(env(wideAntiAir = true), UnitTypeEnum.antiAirTurret, 4, 0), 1e-6f)
    }

    @Test
    fun fabricator() {
        assertEquals(-2.0f, score(env(credits = 1000.0), UnitTypeEnum.fabricator, 0, 0), 1e-6f)
        assertEquals(0.11f, score(env(credits = 3000.0), UnitTypeEnum.fabricator, 0, 0), 1e-6f)
        assertEquals(0.07f / (0.2f * 3 + 2), score(env(credits = 3000.0), UnitTypeEnum.fabricator, 2, 3), 1e-6f)
        assertEquals(-2.0f, score(env(credits = 3000.0), UnitTypeEnum.fabricator, 5, 0), 1e-6f)
    }

    @Test
    fun antiNuke() {
        assertEquals(0.06f, score(env(credits = 5000.0), UnitTypeEnum.AntiNukeLaucher, 0, 0), 1e-6f)
        assertEquals(0.05f / (2 + 0 * 2), score(env(credits = 5000.0), UnitTypeEnum.AntiNukeLaucher, 0, 2), 1e-6f)
        assertEquals(-2.0f, score(env(credits = 5000.0, nukes = false), UnitTypeEnum.AntiNukeLaucher, 0, 0), 1e-6f)
        assertEquals(-2.0f, score(env(credits = 5000.0), UnitTypeEnum.AntiNukeLaucher, 0, 4), 1e-6f)
    }

    @Test
    fun experimentalLandFactoryNeedsHardAndCredits() {
        assertEquals(-2.0f, score(env(credits = 20000.0), UnitTypeEnum.experimentalLandFactory, 0, 0), 1e-6f)
        assertEquals(0.04f, score(env(credits = 20000.0, hard = true), UnitTypeEnum.experimentalLandFactory, 0, 0), 1e-6f)
        assertEquals(0.03f, score(env(credits = 60000.0, hard = true), UnitTypeEnum.experimentalLandFactory, 0, 1), 1e-6f)
    }

    @Test
    fun resourcePoolBuildingIsExcludedWithoutAResourceTile() {
        // 采掘器依赖 findClosestResource()，这里只验证“没有资源点 → 排除”，不去碰那个随机数。
        assertEquals(-2.0f, score(env(resource = false), UnitTypeEnum.extractor, 0, 0), 1e-6f)
    }

    @Test
    fun subclassOnlyReplacesNumbers() {
        val heavy = AiBuildingScoreTable.TurretHeavy()
        assertEquals(0.60f, scoreOf(heavy, UnitTypeEnum.turret, 0, 0), 1e-6f)
        assertEquals(0.50f, scoreOf(heavy, UnitTypeEnum.antiAirTurret, 0, 0), 1e-6f)
        // 其它分支的数字没动
        assertEquals(0.80f, scoreOf(heavy, UnitTypeEnum.landFactory, 0, 0), 1e-6f)
    }

    private fun scoreOf(table: AiBuildingScoreTable, type: UnitType, count: Int, assign: Int) =
        table.score(env(), type, false, count, assign, 5)
}
