package com.corrodinggames.rts.game.ai.custom.rwx_cli_tool;

/**
 * 单人地图的收入倍率覆盖。
 *
 * <p>单人（战役/挑战）没有房间可设收入：{@code GameLogic.loadLevel} 会把
 * {@code roomSettings.incomeMultiplier} 强制写成 1.0。{@code rwx-mission-start --income} 把倍率写进
 * 这个开关，加载时改用它，于是 {@code PlayerTeam.getEconomyMultiplier()} 拿到的房间倍率就是所请求的值
 * （最终收入 = 该倍率 × AI 难度自带的倍率）。默认 1.0 = 完全不改变原版行为，联机对局也走房间自己的值。</p>
 */
public final class RwxIncomeOverride {
    private static final float DEFAULT = 1.0f;
    private static volatile float multiplier = DEFAULT;

    private RwxIncomeOverride() {
    }

    /** 设置单人地图的收入倍率；取值与房间 {@code --income} 一致（0.1–100）。 */
    public static void set(float value) {
        if (!Float.isFinite(value) || value < 0.1f || value > 100f) {
            throw new IllegalArgumentException("income multiplier must be within 0.1..100: " + value);
        }
        multiplier = value;
    }

    public static float value() {
        return multiplier;
    }

    /** 回到默认（测试与进程内重配置用）。 */
    public static void reset() {
        multiplier = DEFAULT;
    }
}
