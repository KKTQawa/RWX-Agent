package com.corrodinggames.rts.gameFramework.mission;

import com.corrodinggames.rts.gameFramework.GameEngine;
import com.corrodinggames.rts.gameFramework.GameMode;

import java.util.concurrent.atomic.AtomicReference;

/** Applies the CLI's nuclear weapons setting to a standalone mission and tracks it across saves. */
public final class RwxMissionNukeRules {
    private record Launch(String mapPath, boolean noNukes) {
    }

    private static final AtomicReference<Launch> pendingLaunch = new AtomicReference<>();
    private static volatile boolean standaloneRules;

    private RwxMissionNukeRules() {
    }

    public static void request(String mapPath, boolean noNukes) {
        pendingLaunch.set(new Launch(mapPath, noNukes));
    }

    public static void cancel(String mapPath) {
        Launch launch = pendingLaunch.get();
        if (launch != null && launch.mapPath().equals(mapPath)) pendingLaunch.compareAndSet(launch, null);
    }

    public static void prepareMap(GameEngine engine, GameMode mode) {
        if (mode == GameMode.normalSave) return;
        standaloneRules = false;
        if (engine.isInGameOrLobby()) return;
        Launch launch = pendingLaunch.get();
        standaloneRules = mode == GameMode.normal && launch != null
                && launch.mapPath().equals(engine.currentMapPath) && pendingLaunch.compareAndSet(launch, null);
        engine.networkEngine.roomSettings.noNukes = standaloneRules && launch.noNukes();
    }

    public static boolean hasStandaloneRules() {
        return standaloneRules;
    }

    public static void restoreSavedRules(boolean standalone) {
        standaloneRules = standalone;
    }

    /** Stock missions such as Flying Fortress already have a launcher placed on the map. */
    public static boolean blocksLauncherActions(GameEngine engine) {
        return standaloneRules && engine.areNukesDisabled();
    }
}
