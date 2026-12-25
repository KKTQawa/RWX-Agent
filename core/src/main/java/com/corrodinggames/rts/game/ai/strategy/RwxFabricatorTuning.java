package com.corrodinggames.rts.game.ai.strategy;

import com.corrodinggames.rts.game.units.UnitType;
import com.corrodinggames.rts.game.units.UnitTypeEnum;
import com.corrodinggames.rts.game.units.custom.CustomUnitConfig;

import java.util.function.BooleanSupplier;

/** Per-AI overrides for the replacement fabricator's native building policy. */
public record RwxFabricatorTuning(Float firstBonus, Float basePriority, int clusterAttempts,
                                 Integer maxEachBase, Integer maxGlobal) {
    public static final RwxFabricatorTuning ORIGINAL = new RwxFabricatorTuning(null, null, 0, null, null);

    public static boolean isReplacement(UnitType type) {
        return type instanceof CustomUnitConfig && type == CustomUnitConfig.getUnitTypeOverride(UnitTypeEnum.fabricator);
    }

    public UnitType clusterType(UnitType type, int attempt, RwxAiV4Tuning tuning) {
        if (type == UnitTypeEnum.fabricator) {
            int legacyAttempts = this == ORIGINAL ? tuning.fabricatorClusterAttempts()
                    : Math.min(RwxAiV4Tuning.ORIGINAL.fabricatorClusterAttempts(), tuning.placementAttempts() - 1);
            return attempt < legacyAttempts ? type : null;
        }
        return attempt < clusterAttempts && isReplacement(type) ? type : null;
    }

    public float scoreCustomBuilding(CustomUnitConfig type, int count, int total, float previous,
                                     BooleanSupplier hasResource) {
        boolean useOverride = this != ORIGINAL && isReplacement(type);
        int baseLimit = useOverride && maxEachBase != null ? maxEachBase : type.maxEachBase;
        int globalLimit = useOverride && maxGlobal != null ? maxGlobal : type.maxGlobal;
        if (type.disableUse || (globalLimit != -1 && total >= globalLimit)
                || (baseLimit != -1 && count >= baseLimit)) {
            return previous;
        }

        float score = useOverride && basePriority != null ? basePriority : type.buildPriority;
        if (count < type.recommendedInEachBaseNum) {
            score = type.recommendedInEachBasePriorityIfUnmet;
        }
        if (count == 0) {
            score += type.nonInBaseExtraPriority;
        }
        if (total == 0) {
            score += useOverride && firstBonus != null ? firstBonus : type.nonGlobalExtraPriority;
        }
        return type.placeOnlyOnResourcePool() && !hasResource.getAsBoolean() ? AiBuildingScoreTable.EXCLUDED : score;
    }
}
