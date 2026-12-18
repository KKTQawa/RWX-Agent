package com.corrodinggames.rts.game.ai.custom.rwx_cua;

/** CUA 键鼠评测模式的全局开关，由 `rwx-battleroom-start --cua` 打开。只影响界面，不改变对局规则。 */
public final class RwxCuaMode {
    private static volatile boolean active;

    private RwxCuaMode() {
    }

    public static void start() {
        active = true;
    }

    public static boolean active() {
        return active;
    }

    /** 设置入口在 CUA 模式下不生效：评测只看战场，不让 Agent 进设置界面。 */
    public static boolean blockSettings() {
        return active;
    }

    /** fps 后面补一行缩放比例，Agent 据此判断画面缩放是否被意外改变。 */
    public static String fpsLabel(String fpsText, float zoom) {
        if (!active) return fpsText;
        return fpsText + "  zoom " + Math.round(zoom * 100.0f) + "%";
    }
}
