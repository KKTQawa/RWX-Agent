package com.corrodinggames.rts.game.ai.custom.rl;

import com.corrodinggames.rts.game.ai.BaseZone;
import com.corrodinggames.rts.game.ai.strategy.AiBuildingScoreTable;
import com.corrodinggames.rts.game.ai.strategy.AiCadence;
import com.corrodinggames.rts.game.ai.strategy.AiContext;
import com.corrodinggames.rts.game.ai.strategy.AiDefinition;
import com.corrodinggames.rts.game.ai.strategy.AiOrders;
import com.corrodinggames.rts.game.ai.strategy.AiPhase;
import com.corrodinggames.rts.game.ai.strategy.AiStrategy;
import com.corrodinggames.rts.game.ai.strategy.RwxFabricatorTuning;
import com.corrodinggames.rts.game.ai.strategy.RwxOriginalAiTuning;
import com.corrodinggames.rts.game.units.BaseUnit;
import com.corrodinggames.rts.game.units.OrderableUnit;
import com.corrodinggames.rts.game.units.UnitType;
import com.corrodinggames.rts.game.units.actions.AbstractUnitAction;
import com.corrodinggames.rts.game.units.buildings.FactoryQueueInterface;

import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Hard-up strategy powered by a bundled model or an explicit JSON override.
 *
 * <p>Each gate swaps one original decision for a config-driven one: which buildings to place, which units to queue, which
 * upgrades to take, the maintenance passes, and a small aggression layer for idle combat units.</p>
 *
 * <p>Only the strategy hooks the engine already exposes are used, so no engine file changes: building
 * placement and builder selection still come from the original {@link BaseZone#tryBuildUnit}, and unit
 * orders go through {@link AiOrders} which re-validates affordability, queue capacity and legality.</p>
 */
public final class AiRlHardStrategy implements AiStrategy {
    /** Stable registration code; custom codes are >= 4 and must never be reused. */
    public static final int CODE = 20;
    public static final String ID = "rwx.ai-rl-hard";
    private static final String STATE_ID = "rwx.ai-rl-hard.v1";
    private static final float FABRICATOR_UPGRADE_INTERVAL = 900f;
    private static final int FABRICATOR_UPGRADE_CREDITS = 6000;
    private static final Set<String> ADVANCED_UNIT_NAMES = Set.of(
            "mechflame", "nautilussubmarine", "nautilussubmarineland",
            "firebee", "experimentalhovertank", "c_experimentaltank",
            "experimentaldropship", "experimentalspider", "experiementalcarrier");
    private Map<UnitType, Float> advancedWeights = Map.of();
    private Map<String, Float> appliedCombatWeights;
    /** 第二份权重：同一局里让两份不同文档互相对打时用（读 {@code rwx.rl.aiConfig2}）。 */
    public static final int CODE_SECOND = 23;
    public static final String ID_SECOND = "rwx.ai-rl-hard-2";
    private static final String STATE_ID_SECOND = "rwx.ai-rl-hard-2.v1";
    /**
     * 只接管战斗单位时给原版建造留的余钱：原版 updateZoneStrategy 的建造门槛按优先级从
     * hasCredits(1300) 一直到 4800，炮塔实测需要攒到 ~2800 才会被选中。
     */

    public static AiDefinition definition() {
        var config = AiRlConfig.current();
        return definitionOf(config, CODE, ID, AiRlConfig.configurableLabel(config), AiRlHardStrategy::new);
    }

    /** 注册 {@code rwx.ai-rl-hard-2}：权重来自 {@code rwx.rl.aiConfig2}，其余与第一份相同。 */
    public static AiDefinition definitionSecond() {
        var config = AiRlConfig.currentSecond();
        return definitionOf(config, CODE_SECOND, ID_SECOND, AiRlConfig.configurableLabel(config),
                () -> new AiRlHardStrategy(AiRlConfig::currentSecond, STATE_ID_SECOND));
    }

    public static AiDefinition definitionV2() {
        return bundledDefinition(24, "rwx.ai-hardup-v2", "Hard-up v2", "hardupv2-gen700.json");
    }

    public static AiDefinition definitionV3() {
        return bundledDefinition(25, "rwx.ai-hardup-v3", "Hard-up v3", "hardupv3-gen345.json");
    }

    /** v4 交付模型（Gen100）；对外版本号 0.5。 */
    public static AiDefinition definitionV4Gen100() {
        return bundledDefinition(26, "rwx.ai-hardup-v4-gen100", "Hardupv4-0.5", "hardupv4-gen100.json");
    }

    /** v4 CMA21 再续训 24 代的终代均值；对外版本号 0.9。 */
    public static AiDefinition definitionV4Gen24() {
        return bundledDefinition(27, "rwx.ai-hardup-v4-gen24", "Hardupv4-0.9", "hardupv4-gen24.json");
    }

    /** v4 奖励目标从 Gen24 续训 100 代的交付冠军（gen-79-16）；对外版本号 1.0。 */
    public static AiDefinition definitionV4Gen79() {
        return bundledDefinition(28, "rwx.ai-hardup-v4-gen79", "Hardupv4-gen79-铁桶1.0", "hardupv4-gen79.json");
    }

    /** v4 微调前的原始基线（gen200，未调参），对打与回放的参照模型；对外版本号 1.5。 */
    public static AiDefinition definitionV4Gen200() {
        return bundledDefinition(29, "rwx.ai-hardup-v4-gen200", "Hardupv4-铁桶1.5", "hardupv4-gen200.json");
    }

    /** 2p CMA 训练第 50 代种群均值（cma-mean），团战/单挑平衡点。 */
    public static AiDefinition definitionV4Gen50() {
        return bundledDefinition(30, "rwx.ai-hardup-v4-gen50", "Hardupv4-铁通v2.0", "hardupv4-gen50.json");
    }

    /** Crossing Large 与 Two Sides Remake 5v5 续训入选的第 100 代 CMA 均值。 */
    // public static AiDefinition definitionIronBucketV3() {
    //     return bundledDefinition(31, "rwx.ai-hardup-v4-iron-bucket-v3", "铁桶3.0", "hardupv4-iron-bucket-v3.json");
    // }

    public static AiDefinition definitionIronBucketV30() {
        return bundledDefinition(32, "rwx.ai-hardup-v4-iron-bucket-3-0", "Hardupv4-铁桶3.0",
                "hardupv4-iron-bucket-3-0.json");
    }

    public static AiDefinition definitionIronBucketV31() {
        return bundledDefinition(33, "rwx.ai-hardup-v4-iron-bucket-3-1", "Hardupv4-铁桶3.1",
                "hardupv4-iron-bucket-3-1.json");
    }

    public static AiDefinition definitionWaterBucketV1() {
        return bundledDefinition(34, "rwx.ai-hardup-v4-water-bucket-1-0", "Hardupv4-水桶1.0",
                "hardupv4-water-bucket-1-0.json");
    }

    private static AiDefinition bundledDefinition(int code, String id, String label, String filename) {
        var config = AiRlConfig.fromBundledResource(filename);
        return definitionOf(config, code, id, label, () -> new AiRlHardStrategy(() -> config, id + ".v1"));
    }

    private static AiDefinition definitionOf(AiRlConfig config, int code, String id, String label,
                                             java.util.function.Supplier<AiRlHardStrategy> factory) {
        AiDefinition definition = AiDefinition
                .custom(code, id, label, label, factory)
                .withIncomeMultiplier(config.incomeMultiplier)
                .withCadence(config.cadence);
        if (config.extendsOriginal) {
            definition = definition.withOriginalPhases(config.baseDifficulty,
                    config.originalPhases.toArray(new AiPhase[0]));
        }
        System.out.println("RWX_RL_AI_BASE " + id + " base=" + config.base
                + " difficulty=" + config.baseDifficulty
                + " income=" + config.incomeMultiplier
                + " phases=" + config.originalPhases);
        return definition;
    }

    /** 该实例读哪一份配置（第一份 / 第二份）。 */
    private final java.util.function.Supplier<AiRlConfig> preset;
    private final String stateId;
    private AiRlConfig config;
    private float buildingTimer;
    private float upgradeTimer;
    private float tacticsTimer;
    private boolean dumpedUnits;
    private final Map<Long, Float> retreatingUntil = new HashMap<>();
    private final Map<Long, Integer> attackHoldUntilTick = new HashMap<>();

    public AiRlHardStrategy() {
        this(AiRlConfig::current, STATE_ID);
    }

    private AiRlHardStrategy(java.util.function.Supplier<AiRlConfig> preset, String stateId) {
        this.preset = preset;
        this.stateId = stateId;
    }

    @Override
    public String id() {
        return stateId;
    }

    /**
     * 建筑选型打分表：只有 {@code buildingScore.enabled=true} 时才返回实例，否则 null =
     * 原版 {@code BaseZone.getBestBuildingToBuild} 的 if 链逐字执行。
     */
    @Override
    public com.corrodinggames.rts.game.ai.strategy.AiBuildingScoreTable buildingScoreTable() {
        return config == null ? null : config.buildingScoreTable();
    }

    @Override
    public RwxFabricatorTuning fabricatorTuning() {
        return config == null ? RwxFabricatorTuning.ORIGINAL : config.fabricatorTuning;
    }

    /**
     * Impossible 的 7 个分支：只有 {@code impossible.enabled=true} 时才返回配置实例，
     * 否则 {@code ORIGINAL}（enabled=false）= 原版行为。
     */
    @Override
    public com.corrodinggames.rts.game.ai.strategy.AiImpossibleBranches rwxImpossibleBranches() {
        return config == null
                ? com.corrodinggames.rts.game.ai.strategy.AiImpossibleBranches.ORIGINAL
                : config.impossibleBranches();
    }

    @Override
    public void onStart(AiContext context, boolean restored) {
        config = preset.get().forSlot(context.team().teamId);
        // 只接管战斗单位时，权重灌进原版选兵表：原版的配比/门槛/节流/采样照旧，
        // 权重是唯一的变量（等权 = 与内置 Hard 同分布）。
        if (config.overrideCombatUnitProduction && !config.overrideUnitProduction
                && !config.unitWeights.isEmpty()) {
            context.team().rwxApplyCombatUnitWeights(config.unitWeights);
            if (config.advancedUnitBoost) {
                appliedCombatWeights = config.unitWeights;
                Map<UnitType, Float> candidates = new HashMap<>();
                for (var type : typesByName(context).entrySet()) {
                    Float weight = config.unitWeights.get(type.getKey());
                    if (weight != null && ADVANCED_UNIT_NAMES.contains(type.getKey())) {
                        candidates.put(type.getValue(), weight * config.advancedUnitMultiplier);
                    }
                }
                advancedWeights = candidates;
            }
        }
        if (!restored) {
            // Start ready to act on the first cadence rather than after a full interval.
            buildingTimer = config.buildingAttemptFrames;
            upgradeTimer = config.fabricatorSurplus ? FABRICATOR_UPGRADE_INTERVAL : config.upgradeIntervalFrames;
            tacticsTimer = config.tacticsIntervalFrames;
        }
    }

    // ---------------------------------------------------------------- definition-level gates

    @Override
    public boolean overridesBuildingProduction() {
        return config != null && config.overrideBuildingProduction;
    }

    @Override
    public boolean overridesUnitProduction() {
        return config != null && config.overrideUnitProduction;
    }

    @Override
    public boolean overridesCombatUnitProduction() {
        return config != null && config.overrideCombatUnitProduction;
    }

    @Override
    public boolean overridesUpgrades() {
        // 升级不再整段接管：原版两段抽签照跑，配置只提供门槛/冷却/每次处理数。
        return false;
    }

    @Override
    public float upgradeBankCredits() {
        AiRlConfig cfg = config;
        return cfg != null && cfg.overrideUpgrades ? cfg.upgradeBankCredits : 4100f;
    }

    @Override
    public float upgradeIntervalFrames() {
        AiRlConfig cfg = config;
        // v3 uses its own frame schedule. The legacy field specifies a cooldown in excess of the cadence.
        return cfg != null && cfg.overrideUpgrades && cfg.originalTuning == RwxOriginalAiTuning.ORIGINAL
                ? Math.max(0f, cfg.upgradeIntervalFrames - cfg.cadence.strategy()) : 0f;
    }

    @Override
    public RwxOriginalAiTuning originalTuning() {
        return config == null ? RwxOriginalAiTuning.ORIGINAL : config.originalTuning;
    }

    @Override
    public float originalBuildingIntervalFrames() {
        return config == null ? 0f : config.originalBuildingIntervalFrames;
    }

    @Override
    public int upgradeMaxPerCycle() {
        AiRlConfig cfg = config;
        return cfg != null && cfg.overrideUpgrades ? cfg.upgradeMaxPerCycle : 0;
    }

    @Override
    public int combatUnitsPerCycle() {
        AiRlConfig cfg = config;
        return cfg != null && cfg.overrideCombatUnitProduction ? cfg.unitMaxPerCycle : 12;
    }

    @Override
    public boolean overridesTransportWaiting() {
        return config != null && config.overrideTransportWaiting;
    }

    // ---------------------------------------------------------------- economy maintenance

    /**
     * The original economy phase does these passes on its own. When its phases are retained this
     * callback must stay silent, so each pass is only re-issued when the config asks for it and the
     * original ECONOMY phase is switched off.
     */
    @Override
    public void onEconomy(AiContext context, float elapsedFrames) {
        AiRlConfig cfg = config;
        if (!advancedWeights.isEmpty()) {
            Map<String, Float> weights = weightsForAvailableFactories(
                    cfg.unitWeights, advancedWeights, context.ownUnits());
            if (!weights.equals(appliedCombatWeights)) {
                context.team().rwxApplyCombatUnitWeights(weights);
                appliedCombatWeights = weights;
            }
        }
        if (cfg == null || !cfg.economyMaintenance) return;
        for (BaseZone base : context.originalBases()) {
            if (base == null || base.isDestroyed) continue;
            if (cfg.economyHarvesters) base.buildRecommendedHarvesters();
            if (cfg.economyReclaim) base.sendHarvesterToReclaim();
            if (cfg.economyRepair) base.repairDamagedBuildings();
            if (cfg.economyRetarget) base.retargetHarvestersToBetterBuilding();
        }
    }

    @Override
    public float buildingAttemptFrames() {
        AiRlConfig cfg = config;
        // 只有接管建造时才改动原版的建造节拍；闸门关着必须返回 0（= 原版自己的 270+id%15），
        // 否则“默认值”就已经不是原版行为了。
        if (cfg == null || !cfg.overrideBuildingProduction) return 0f;
        return cfg.buildingAttemptFrames;
    }

    static Map<String, Float> weightsForAvailableFactories(Map<String, Float> baseWeights,
            Map<UnitType, Float> advancedWeights, List<OrderableUnit> units) {
        Map<String, Float> weights = new HashMap<>(baseWeights);
        for (OrderableUnit factory : units) {
            if (!(factory instanceof FactoryQueueInterface) || factory.isDead
                    || factory.buildProgress < 1f) continue;
            for (var candidate : advancedWeights.entrySet()) {
                AbstractUnitAction action = factory.getUnitAction(candidate.getKey());
                if (action != null && !action.isAiDisabled(factory) && !action.isNotAvailable(factory)) {
                    weights.put(candidate.getKey().getUnitTypeId().toLowerCase(java.util.Locale.ROOT), candidate.getValue());
                }
            }
        }
        return weights;
    }

    // ---------------------------------------------------------------- building production

    @Override
    public void onBuildingProduction(AiContext context, float elapsedFrames) {
        AiRlConfig cfg = config;
        // AiRuntime 每帧无条件调用所有回调，闸门必须在回调自己身上：开关关着就一个字都不能动，
        // 否则 building.priority 非空就等于偷偷接管了建造（曾让“全关=原版”的配置 200 局全败）。
        if (cfg == null || !cfg.overrideBuildingProduction) return;
        buildingTimer += elapsedFrames;
        if (buildingTimer < cfg.buildingAttemptFrames) return;
        buildingTimer = 0f;
        List<BaseZone> bases = context.originalBases();
        if (bases.isEmpty()) return;
        // 没有自定义建造优先级时，行为与原版完全一致：只把“多久跑一次”
        // 交给 building.attemptIntervalFrames 控制，选什么、放哪里都用原版逻辑。
        if (cfg.buildingPriority.isEmpty()) {
            context.setCustomBuildingTick(true);
            try {
                for (BaseZone base : bases) {
                    if (base == null || base.isDestroyed || base.getStage() == null) continue;
                    base.rwxRunEconomyTick();
                }
            } finally {
                context.setCustomBuildingTick(false);
            }
            return;
        }
        if (context.credits() < cfg.buildingBankCredits) return;
        List<OrderableUnit> own = context.ownUnits();
        Map<String, UnitType> byName = typesByName(context);
        for (String wanted : cfg.buildingPriority) {
            if (cfg.buildingDisabled.contains(wanted)) continue;
            UnitType type = byName.get(wanted);
            if (type == null || !type.isBuildingUnit()) continue;
            int cap = cfg.buildingMaxCount.getOrDefault(wanted, -1);
            if (cap >= 0 && countOwn(own, wanted) >= cap) continue;
            for (BaseZone base : bases) {
                if (base == null || base.isDestroyed) continue;
                if (base.tryBuildUnit(type)) return;
            }
        }
    }

    // ---------------------------------------------------------------- unit production

    @Override
    public void onUnitProduction(AiContext context, float elapsedFrames) {
        AiRlConfig cfg = config;
        // 全量接管才走自定义抽签；只接管战斗单位时由原版流程生产（权重已在上面的 override 表里）。
        if (cfg == null || !cfg.overrideUnitProduction) return;
        if (cfg.unitReinforcement) {
            for (BaseZone base : context.originalBases()) {
                if (base != null && !base.isDestroyed) base.requestReinforcement();
            }
        }
        if (cfg.unitWeights.isEmpty()) return;
        dumpFactoriesOnce(context, cfg);
        int queued = 0;
        for (OrderableUnit unit : context.ownUnits()) {
            if (queued >= cfg.unitMaxPerCycle) return;
            if (!(unit instanceof FactoryQueueInterface) || unit.isDead) continue;
            // 只接管战斗单位时，必须给原版的建造/补工程车留出钱：
            // 原版 updateZoneStrategy 的最低门槛是 hasCredits(1300)
            float reserve = cfg.unitReserveCredits;
            if (reserve <= 0f && cfg.overrideCombatUnitProduction) reserve = cfg.buildingReserveCredits;
            if (context.credits() < reserve) return;
            UnitType type = chooseUnit(context, cfg, unit);
            // One factory that cannot build anything must not stop the others.
            if (type == null) continue;
            if (context.orders().tryProduceUnit(type, unit)) queued++;
        }
    }

    /**
     * Weighted choice restricted to what <em>this</em> factory can actually build. The engine owns the
     * legality check ({@link OrderableUnit#getUnitAction(UnitType)}), so a weight list may name types
     * from several factories and each one only gets the subset it produces.
     */
    private UnitType chooseUnit(AiContext context, AiRlConfig cfg, OrderableUnit factory) {
        Map<String, UnitType> byName = typesByName(context);
        List<String> names = new ArrayList<>();
        List<Float> weights = new ArrayList<>();
        float total = 0f;
        for (Map.Entry<String, Float> entry : cfg.unitWeights.entrySet()) {
            UnitType type = byName.get(entry.getKey());
            if (type == null || type.isBuildingUnit()) continue;
            // 只挑战斗单位：建造者、运输、采集类留给原版 AI
            if (type.canMove()) continue;
            if (BaseUnit.findAttackDamageSource(type) instanceof OrderableUnit source
                    && source.canTransportUnits()) continue;
            if (factory.getUnitAction(type) == null) continue;
            names.add(entry.getKey());
            weights.add(entry.getValue());
            total += entry.getValue();
        }
        if (names.isEmpty() || total <= 0f) return null;
        long salt = context.tick() * 31L + context.team().teamId * 1000003L + names.size();
        float pick = (Math.floorMod(salt * 1103515245L + 12345L, 1000) / 1000f) * total;
        for (int index = 0; index < names.size(); index++) {
            pick -= weights.get(index);
            if (pick <= 0f) return byName.get(names.get(index));
        }
        return byName.get(names.get(names.size() - 1));
    }

    /**
     * Diagnostic used by {@code evaluate/RL/AI Hard-up/optimize.py} when it needs the real
     * factory -> producible-unit mapping. Enabled with {@code -Drwx.rl.dumpUnits=1}.
     */
    private void dumpFactoriesOnce(AiContext context, AiRlConfig cfg) {
        // At the first production call only the command center exists, which says nothing about
        // unit factories; wait until the base has had time to put factories down.
        if (dumpedUnits || context.tick() < 6000 || System.getProperty("rwx.rl.dumpUnits") == null) return;
        dumpedUnits = true;
        Map<String, UnitType> byName = typesByName(context);
        for (OrderableUnit unit : context.ownUnits()) {
            if (!(unit instanceof FactoryQueueInterface) || unit.isDead) continue;
            List<String> feasible = new ArrayList<>();
            for (Map.Entry<String, Float> entry : cfg.unitWeights.entrySet()) {
                UnitType type = byName.get(entry.getKey());
                if (type == null || type.isBuildingUnit()) continue;
                if (unit.getUnitAction(type) != null) feasible.add(entry.getKey());
            }
            System.out.println("RWX_RL_FACTORY " + unit.getUnitType().getUnitTypeId()
                    + " feasible=[" + String.join(", ", feasible) + "]");
        }
    }

    // ---------------------------------------------------------------- upgrades

    @Override
    public void onUpgrades(AiContext context, float elapsedFrames) {
        if (config == null || !config.fabricatorSurplus) return;
        upgradeTimer = Math.min(FABRICATOR_UPGRADE_INTERVAL, upgradeTimer + elapsedFrames);
        if (upgradeTimer < FABRICATOR_UPGRADE_INTERVAL || context.credits() < FABRICATOR_UPGRADE_CREDITS
                || context.tick() < AiBuildingScoreTable.FABRICATOR_SURPLUS_START_TICK) return;
        for (OrderableUnit unit : context.ownUnits()) {
            String name = unit.getUnitType().getUnitTypeId();
            if (unit.buildProgress >= 1f && ("fabricatorT1".equals(name) || "fabricatorT2".equals(name))
                    && context.orders().tryUpgrade(unit, null)) {
                upgradeTimer = 0f;
                return;
            }
        }
    }

    // ---------------------------------------------------------------- tactics

    /**
     * Small aggression/retreat layer. It only touches units with no current order, so with the
     * original TACTICS phase retained the group AI keeps priority and this becomes a filler.
     */
    @Override
    public void onTactics(AiContext context, float elapsedFrames) {
        AiRlConfig cfg = config;
        if (cfg == null || !cfg.tacticsEnabled) return;
        tacticsTimer += elapsedFrames;
        if (tacticsTimer < cfg.tacticsIntervalFrames) return;
        tacticsTimer = 0f;

        List<OrderableUnit> own = context.ownUnits();
        List<BaseUnit> enemies = context.visibleEnemies();
        float homeX = 0f;
        float homeY = 0f;
        int homes = 0;
        for (OrderableUnit unit : own) {
            if (!unit.bI()) continue;
            homeX += unit.posX;
            homeY += unit.posY;
            homes++;
        }
        if (homes == 0) {
            for (OrderableUnit unit : own) {
                homeX += unit.posX;
                homeY += unit.posY;
                homes++;
            }
        }
        if (homes == 0) return;
        homeX /= homes;
        homeY /= homes;

        int now = context.tick();
        for (OrderableUnit unit : own) {
            if (unit.bI() || unit.isBuilder || unit.isDead) continue;
            float hpPercent = unit.maxHealth <= 0f ? 100f : unit.currentHealth / unit.maxHealth * 100f;
            Float retreatUntil = retreatingUntil.get(unit.objectId);
            boolean retreating = retreatUntil != null && now < retreatUntil;
            if (hpPercent < cfg.retreatHpPercent && !retreating) {
                retreatingUntil.put(unit.objectId, (float) (now + 300));
                context.orders().move(homeX, homeY, unit);
                continue;
            }
            if (retreating) continue;
            if (hpPercent >= cfg.resumeHpPercent) retreatingUntil.remove(unit.objectId);
            if (unit.getCurrentWaypoint() != null) continue;
            Integer hold = attackHoldUntilTick.get(unit.objectId);
            if (hold != null && now < hold) continue;
            attackHoldUntilTick.put(unit.objectId, now + 90);
            BaseUnit target = nearest(enemies, unit);
            if (target == null) continue;
            if (cfg.tacticsFocusFire) {
                context.orders().attack(target, unit);
            } else if (cfg.tacticsAttackMove) {
                double dx = target.posX - unit.posX;
                double dy = target.posY - unit.posY;
                double length = Math.max(1e-4, Math.hypot(dx, dy));
                float distance = Math.min((float) length, cfg.stagingDistance);
                context.orders().attackMove(
                        unit.posX + (float) (dx / length * distance),
                        unit.posY + (float) (dy / length * distance),
                        unit);
            } else {
                context.orders().attack(target, unit);
            }
        }
    }

    private static BaseUnit nearest(List<BaseUnit> enemies, OrderableUnit unit) {
        BaseUnit best = null;
        double bestDistance = Double.MAX_VALUE;
        for (BaseUnit enemy : enemies) {
            if (enemy == null || enemy.isDead || enemy.team == null) continue;
            double distance = Math.hypot(enemy.posX - unit.posX, enemy.posY - unit.posY);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = enemy;
            }
        }
        return best;
    }

    // ---------------------------------------------------------------- shared helpers

    /**
     * Counts the configured type plus its upgrade chain (`landFactory` also counts
     * `landFactoryT2`), so a cap survives buildings upgrading themselves. Types whose own name
     * already carries a tier (`extractorT1`) only match that exact tier.
     */
    private static int countOwn(List<OrderableUnit> own, String typeName) {
        int count = 0;
        for (OrderableUnit unit : own) {
            String name = unit.getUnitType().getUnitTypeId();
            if (name.equalsIgnoreCase(typeName)) {
                count++;
            } else if (typeName.toLowerCase(java.util.Locale.ROOT).matches(".*t[0-9]$") == false
                    && name.toLowerCase(java.util.Locale.ROOT).startsWith(typeName.toLowerCase(java.util.Locale.ROOT) + "t")) {
                count++;
            }
        }
        return count;
    }

    private static Map<String, UnitType> typesByName(AiContext context) {
        Map<String, UnitType> result = new HashMap<>();
        for (UnitType type : context.unitTypes()) {
            result.put(type.getUnitTypeId().toLowerCase(java.util.Locale.ROOT), type);
        }
        return result;
    }

    // ---------------------------------------------------------------- save state

    @Override
    public void writeState(DataOutputStream output) throws IOException {
        output.writeInt(1);
        output.writeFloat(buildingTimer);
        output.writeFloat(upgradeTimer);
        output.writeFloat(tacticsTimer);
    }

    @Override
    public void readState(DataInputStream input) throws IOException {
        int version = input.readInt();
        if (version != 1) throw new IOException("Unsupported RL AI state version: " + version);
        buildingTimer = input.readFloat();
        upgradeTimer = input.readFloat();
        tacticsTimer = input.readFloat();
    }

    @SuppressWarnings("unused")
    private static AiCadence standardCadence() {
        return AiCadence.STANDARD;
    }

    @SuppressWarnings("unused")
    private static Comparator<UnitType> byName() {
        return Comparator.comparing(UnitType::getUnitTypeId);
    }
}
