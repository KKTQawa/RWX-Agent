package com.corrodinggames.rts.gameFramework.mission;

import com.corrodinggames.rts.game.PlayerTeam;
import com.corrodinggames.rts.game.units.BaseUnit;
import com.corrodinggames.rts.game.units.buildings.CommandCenter;
import com.corrodinggames.rts.gameFramework.GameEngine;

/**
 * Run-level override for a match's victory condition.
 *
 * <p>Evaluation matches are already scored as "my command center died" / "every enemy command center
 * died" (see {@code evaluate/preprocess.js}), but a stock skirmish map keeps playing until a team has
 * no builder or mobile unit left. {@code --win-condition=commandCenter} (or the system property
 * {@code -Drwx.winCondition}) makes the engine end the match at the same moment the scored window is
 * cut, so the end screen, the recorded outcome and the scoring window agree.</p>
 *
 * <p>Campaign ({@code type=mission}) and challenge ({@code type=challenge}) maps are also overridden,
 * because the evaluation treats them as ordinary matches too. Only the enemy-side rule
 * ({@link MissionEngine#waveSpawnMode}) is replaced there: the player-side rule keeps the map default,
 * since a mission can legitimately start without a command center (units still inside transports,
 * scripted drops) and a symmetric override would declare a loss at tick 0. Survival maps are left
 * alone. The override is installed once per process from the launch arguments and applied when a map
 * has finished loading, so it never changes the global default. Every client of a networked match must
 * pass the same value: a mismatch changes the tick at which the game ends and can desynchronise the
 * room. Absent the flag the map's own {@code winCondition} stays in force.</p>
 */
public final class RwxWinCondition {
    /** System property read when the launch argument is absent; same values as the argument. */
    public static final String PROPERTY = "rwx.winCondition";
    /** Keep whatever the map declares (the default, and the only value normal play needs). */
    public static final String MAP = "map";
    /** A team loses when every command center (or map objective) it owns is gone. */
    public static final String COMMAND_CENTER = "commandCenter";

    private static final String[] VALUES = {
        MAP, COMMAND_CENTER, "allUnitsAndBuildings", "allBuildings", "noConstructionOrTech",
    };

    private static volatile String requested = MAP;
    /** Mission-only override waiting for the map's starting units to be available. */
    private static volatile WaveSpawnMode pendingMode;

    private RwxWinCondition() {
    }

    /** Canonical name for a launch value; throws instead of silently falling back to the map rule. */
    public static String parse(String value) {
        if (value == null || value.trim().isEmpty()) return MAP;
        String trimmed = value.trim();
        for (String candidate : VALUES) {
            if (candidate.equalsIgnoreCase(trimmed)) return candidate;
        }
        throw new IllegalArgumentException(
            "--win-condition must be one of " + String.join(", ", VALUES) + ": " + value);
    }

    public static void install(String value) {
        requested = parse(value);
        pendingMode = null;
    }

    /** Canonical name of the mode in force, for logs and evidence rows. */
    public static String active() {
        return requested;
    }

    /**
     * Applies the installed mode right after {@link MissionEngine} has read the map settings.
     *
     * <p>Skirmish maps get both sides replaced (they are symmetric). Campaign/challenge maps get only
     * the enemy-side rule — see the class comment. Survival maps keep their own waves.</p>
     */
    public static void apply(MissionEngine engine) {
        if (engine == null) return;
        pendingMode = null;
        if (MAP.equals(requested)) return;
        WaveSpawnMode mode = modeOf(requested);
        if (!engine.isSkirmish) {
            if (engine.isSurvival) {
                GameEngine.log("RWX win condition ignored on survival map: " + requested);
                return;
            }
            pendingMode = mode;
            return;
        }
        engine.waveSpawnMode = mode;
        // Every skirmish map uses one mode for both sides; keep them equal after the override.
        engine.defeatWaveMode = mode;
        GameEngine.log("RWX win condition: " + requested);
    }

    /**
     * Resolves the campaign/challenge override once the units are loaded and before checking victory.
     *
     * <p>With no enemy command center, {@code commandCenter} would declare a win on the very first
     * check (the "already defeated" state is the initial one) while every enemy unit is still alive;
     * that is exactly what happened on mission 1/2/9/10 and 1v3 Island. Keeping the map's own rule
     * there is the only sane outcome.</p>
     *
     * <p>Decided once: a level that spawns its enemy command center later keeps the map rule for the
     * whole match. Such a level cannot be scored by command centers anyway.</p>
     */
    public static void beforeVictoryCheck(GameEngine engine, MissionEngine mission) {
        WaveSpawnMode mode = pendingMode;
        if (mode == null || engine == null || mission == null) return;
        pendingMode = null;
        if (hasEnemyCommandCenter(engine)) {
            mission.waveSpawnMode = mode;
            GameEngine.log("RWX win condition (mission enemy side only): " + requested);
        } else {
            GameEngine.log("RWX win condition fallback: enemy has no command center, keeping map rule");
        }
    }

    /** Describes the enemy-side victory rule of the loaded mission. */
    public static String describeMissionVictory(MissionEngine mission) {
        if (mission == null) return "地图未配置胜利条件";
        return switch (mission.waveSpawnMode) {
            case commandCenter -> "摧毁敌方所有指挥中心";
            case mainBuildings -> "摧毁敌方所有主要建筑（如工厂）";
            case allBuildings -> "摧毁敌方所有建筑";
            case allUnitsAndBuildings -> "消灭敌方所有单位并摧毁所有建筑";
            case noConstructionOrTech -> "消灭敌方所有可移动单位及具有生产能力的建筑";
            case requiredObjectives -> "完成关卡标记的全部任务目标";
            case none -> mission.isSurvival ? "撑过关卡设定的敌军波次" : "地图未配置胜利条件";
        };
    }

    /**
     * Command-center targets the player can still destroy: a real command center, or the map's custom
     * {@code commandCenter} unit flagged {@code isTargetable} ({@code a(commandCenter, …)} in
     * MissionEngine accepts both).
     */
    private static boolean hasEnemyCommandCenter(GameEngine engine) {
        PlayerTeam player = engine.playerTeam != null ? engine.playerTeam : PlayerTeam.k(0);
        if (player == null) return false;
        for (BaseUnit unit : BaseUnit.bE) {
            if (unit == null || unit.isDead || unit.team == null) continue;
            if (!(unit instanceof CommandCenter) && !unit.isTargetable) continue;
            if (player.c(unit.team)) return true;
        }
        return false;
    }

    private static WaveSpawnMode modeOf(String value) {
        if ("allUnitsAndBuildings".equals(value)) return WaveSpawnMode.allUnitsAndBuildings;
        if ("allBuildings".equals(value)) return WaveSpawnMode.allBuildings;
        if ("noConstructionOrTech".equals(value)) return WaveSpawnMode.noConstructionOrTech;
        return WaveSpawnMode.commandCenter;
    }
}
