package com.corrodinggames.rts.game.units;

import com.corrodinggames.rts.game.units.actions.AbstractUnitAction;
import com.corrodinggames.rts.game.units.actions.SelectUnitTypeAction;
import com.corrodinggames.rts.game.units.custom.AnimationSet;
import com.corrodinggames.rts.game.units.custom.PlacementRules;
import com.corrodinggames.rts.game.units.custom.price.UnitPrice;
import com.corrodinggames.rts.gameFramework.graphics.Texture;

import java.util.ArrayList;

/* JADX INFO: renamed from: com.corrodinggames.rts.game.units.as */
/* JADX INFO: loaded from: game-lib.jar:com/corrodinggames/rts/game/units/as.class */
public interface UnitType {
    boolean isAvailableInDemo();

    /** True while the room rules block this unit (e.g. nuke units with noNukes set). */
    /* JADX INFO: renamed from: w */
    boolean isLocked();

    /* JADX INFO: renamed from: a */
    BaseUnit createUnitInstance();

    /* JADX INFO: renamed from: d */
    SelectUnitTypeAction getSelectUnitTypeAction();

    /** Build price, as a plain credit number. */
    /* JADX INFO: renamed from: c */
    int getPriceCredits();

    /* JADX INFO: renamed from: b */
    int getPriceCreditsForLevel(int i);

    /* JADX INFO: renamed from: u */
    UnitPrice getPrice();

    /* JADX INFO: renamed from: d */
    UnitPrice getPriceForLevel(int i);

    /* JADX INFO: renamed from: B */
    UnitPrice getStreamingCost();

    /* JADX INFO: renamed from: z */
    Texture getBuildIconTexture();

    /* JADX INFO: renamed from: y */
    boolean hasCreditResourceCost();

    /* JADX INFO: renamed from: D */
    float getBuildSpeed();

    /* JADX INFO: renamed from: g */
    int getTechLevel();

    boolean isBuildingUnit();

    /** True for builders; [ai]useAsBuilder / [core]isBuilder on custom units. */
    /* JADX INFO: renamed from: l */
    boolean canMove();

    /** True when the unit is left out of the unit cap; custom key ignoreInUnitCapCalculation. */
    /* JADX INFO: renamed from: k */
    boolean isIgnoredInUnitCount();

    /** True when the AI may use this unit to build; [ai]useAsBuilder. */
    /* JADX INFO: renamed from: m */
    boolean canUnitAttack();

    /** True when the AI may use this unit to harvest; [ai]useAsHarvester. */
    /* JADX INFO: renamed from: n */
    boolean isHarvester();

    /** Movement type of the unit (LAND / WATER / AIR / HOVER ...). */
    /* JADX INFO: renamed from: o */
    UnitMovementType getMovementType();

    /** True when the unit may only be placed on a resource pool; [ai]placeOnlyOnResPool. */
    /* JADX INFO: renamed from: p */
    boolean placeOnlyOnResourcePool();

    /* JADX INFO: renamed from: q */
    PlacementRules getPlacementRules();

    /* JADX INFO: renamed from: e */
    String getUnitName();

    /* JADX INFO: renamed from: f */
    String getUnitDescription();

    /* JADX INFO: renamed from: i */
    String getUnitTypeDescriptionShort();

    /* JADX INFO: renamed from: h */
    void rebuildActionLists();

    /* JADX INFO: renamed from: a */
    ArrayList<AbstractUnitAction> getActionsForLevel(int i);

    /* JADX INFO: renamed from: v */
    String getUnitTypeId();

    /* JADX INFO: renamed from: x */
    AnimationSet getAnimationSet();

    /* JADX INFO: renamed from: a */
    int getExtraBuildRange(BaseUnit baseUnit);
}
