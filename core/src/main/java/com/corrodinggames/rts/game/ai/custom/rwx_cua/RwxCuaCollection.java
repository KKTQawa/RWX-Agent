package com.corrodinggames.rts.game.ai.custom.rwx_cua;

import com.corrodinggames.rts.game.PlayerTeam;
import com.corrodinggames.rts.game.ai.AIController;
import com.corrodinggames.rts.game.ai.custom.rl.AiRlConfig;
import com.corrodinggames.rts.game.ai.strategy.AiDefinition;
import com.corrodinggames.rts.game.ai.strategy.AiRegistry;
import com.corrodinggames.rts.gameFramework.GameEngine;
import com.corrodinggames.rts.gameFramework.ReplayEngine;
import com.corrodinggames.rts.gameFramework.mission.RwxWinCondition;
import com.corrodinggames.rts.gameFramework.network.GameRoomSettings;
import io.github.rwx.app.MicroJson;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;

/** One collection match per desktop process. */
public final class RwxCuaCollection {
    private static volatile Runnable desktopClose;
    private static volatile boolean armed;
    private static volatile Match match;
    private static boolean draw;
    private static volatile CompletableFuture<Void> finish;

    private record Match(GameEngine engine, Path directory, String replayPath,
                         CompletableFuture<Void> metadata) {}

    private RwxCuaCollection() {}

    public static void installDesktopClose(Runnable close) {
        desktopClose = close;
    }

    public static void arm() {
        if (desktopClose == null) throw new IllegalStateException("--collect requires the desktop GUI");
        if (armed || match != null) throw new IllegalStateException("Collection already armed for this process");
        armed = true;
    }

    public static void armOnDesktopLaunch() {
        arm();
        ReplayEngine.requestLocalRecording();
        Path directory = Path.of(System.getProperty("launch.dir", ".")).toAbsolutePath();
        write(directory, "cua-collection-ready.json", Map.of("pid", ProcessHandle.current().pid()));
    }

    public static void cancelArm() {
        if (match == null) armed = false;
    }

    public static boolean active() {
        return armed || match != null;
    }

    public static void gameLoaded(GameEngine engine) {
        if (!armed || match != null) return;
        RwxCuaMode.start();
        Path directory = Path.of(System.getProperty("launch.dir", ".")).toAbsolutePath();
        GameRoomSettings room = engine.networkEngine.roomSettings;
        ReplayEngine replay = engine.replayEngine;
        String replayPath = replay.isRecording() ? replay.a(replay.getReplayFilePath(), false).getAbsolutePath() : null;
        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("startedAt", Instant.now().toString());
        metadata.put("engineVersion", engine.getVersionString());
        metadata.put("engineVersionCode", engine.getVersionCode(true));
        metadata.put("pid", ProcessHandle.current().pid());
        metadata.put("map", engine.getCurrentMapName());
        metadata.put("mapPath", engine.currentMapPath);
        metadata.put("seed", engine.globalSeed);
        metadata.put("roomSeed", room.randomSeed);
        metadata.put("incomeMultiplier", room.incomeMultiplier);
        metadata.put("fogMode", room.fogMode);
        metadata.put("revealedMap", room.revealedMap);
        metadata.put("noNukes", engine.areNukesDisabled());
        metadata.put("startingCreditsCode", room.startingCredits);
        metadata.put("startingUnitsCode", room.startingUnits);
        metadata.put("sharedControl", room.sharedControl);
        metadata.put("winConditionOverride", RwxWinCondition.active());
        metadata.put("defaultAiDifficulty", room.aiDifficulty);
        metadata.put("replayPath", replayPath);
        metadata.put("aiConfigPath", System.getProperty(AiRlConfig.PROPERTY));
        metadata.put("aiConfig2Path", System.getProperty(AiRlConfig.PROPERTY2));
        List<Map<String, Object>> teams = new ArrayList<>();
        for (PlayerTeam team : PlayerTeam.getTeams()) {
            boolean ai = team instanceof AIController;
            Integer difficulty = ai ? team.getTeamColorId() : null;
            AiDefinition definition = difficulty == null ? null : AiRegistry.find(difficulty);
            Map<String, Object> player = new LinkedHashMap<>();
            player.put("name", team.teamName);
            player.put("spawn", team.teamId + 1);
            player.put("team", team.teamColorId + 1);
            player.put("teamLabel", team.getTeamSlotLabel());
            player.put("local", team == engine.playerTeam);
            player.put("ai", ai);
            player.put("difficulty", difficulty);
            player.put("aiId", definition == null ? null : definition.id());
            player.put("difficultyName", definition == null ? null : definition.displayName());
            player.put("incomeMultiplier", team.getEconomyMultiplier());
            teams.add(player);
        }
        metadata.put("players", teams);
        match = new Match(engine, directory, replayPath,
                CompletableFuture.runAsync(() -> write(directory, "cua-match.json", metadata)));
        armed = false;
    }

    public static void mutualElimination() {
        if (match != null && finish == null) draw = true;
    }

    public static void afterTick(GameEngine engine) {
        Match current = match;
        if (current == null || finish != null) return;
        String result;
        if (draw || (engine.hasWonGame && engine.hasLostGame)) result = "draw";
        else if (engine.hasLostGame) result = "defeat";
        else if (engine.hasWonGame) result = "victory";
        else return;
        try {
            engine.replayEngine.d();
        } catch (IOException error) {
            GameEngine.log("CUA terminal replay checksum: " + error);
        }
        engine.isPaused = true;
        finish(current, result, true);
    }

    /** The renderer has stopped by the time a manually closed desktop reaches this callback. */
    public static void windowClosed() {
        Match current = match;
        if (current == null) return;
        finish(current, "aborted", false).join();
    }

    private static synchronized CompletableFuture<Void> finish(Match current, String result, boolean close) {
        if (finish != null) return finish;
        GameEngine engine = current.engine();
        ReplayEngine replay = engine.replayEngine;
        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("outcome", result);
        metadata.put("endedAt", Instant.now().toString());
        metadata.put("tick", engine.currentTick);
        metadata.put("gameTimeMs", engine.gameTimeMillis);
        metadata.put("winCondition", RwxWinCondition.describeMissionVictory(engine.missionEngine));
        boolean recording = replay.isRecording();
        if (recording && !"aborted".equals(result)) {
            replay.setRecordingOutcome("draw".equals(result) ? "stalemate" : result);
        }
        finish = current.metadata().handleAsync((unused, error) -> {
            if (error != null) GameEngine.log("CUA match metadata: " + error);
            try {
                try {
                    write(current.directory(), "cua-result.json", metadata);
                } finally {
                    if (recording) replay.e();
                }
                write(current.directory(), "cua-finalized.json", Map.of(
                        "replayFinalized", recording && current.replayPath() != null
                                && Files.isRegularFile(Path.of(current.replayPath()))));
            } catch (RuntimeException failure) {
                GameEngine.log("CUA collection finalization: " + failure);
            } finally {
                if (close) desktopClose.run();
            }
            return null;
        });
        return finish;
    }

    private static void write(Path directory, String name, Map<String, Object> value) {
        Path temporary = directory.resolve(name + ".tmp");
        try {
            Files.writeString(temporary, MicroJson.encode(value) + "\n");
            Files.move(temporary, directory.resolve(name), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException error) {
            throw new IllegalStateException("Cannot write CUA metadata: " + name, error);
        }
    }
}
