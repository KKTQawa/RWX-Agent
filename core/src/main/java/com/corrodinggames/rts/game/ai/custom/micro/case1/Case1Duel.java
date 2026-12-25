package com.corrodinggames.rts.game.ai.custom.micro.case1;

import com.corrodinggames.rts.game.*;
import com.corrodinggames.rts.game.ai.AIController;
import com.corrodinggames.rts.game.ai.custom.micro.*;
import com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliTool;
import com.corrodinggames.rts.game.ai.custom.util.AiMapGraph;
import com.corrodinggames.rts.game.units.*;
import com.corrodinggames.rts.gameFramework.*;
import com.corrodinggames.rts.gameFramework.GameObject;
import java.nio.file.*;
import java.util.*;
import static com.corrodinggames.rts.game.ai.custom.micro.MicroData.map;

public final class Case1Duel implements MicroCase {
    /** Lake map uses its own team slots: 0 is the agent, 1 is the opponent. */
    public static final int SELF_TEAM=0, ENEMY_TEAM=1;
    private static int MAX_SIDE=5;
    private static int SPAWN_CLUSTER_SPACING=50;
    private static String SELF_TYPE="mechMinigun",ENEMY_TYPE="c_mammothTank";
    private static String FIXED_MAP="evaluate/resource/maps/环湖_单挑.tmx";
    private Case1Map.Layout generated;
    private static void configure(MicroConfig config) {
        Case1Map.configure(config.tuning);
        MAX_SIDE=config.tuning.integer("forces.maxPerSide",5);
        SPAWN_CLUSTER_SPACING=config.tuning.integer("forces.spawnClusterSpacing",
                config.tuning.integer("forces.spawnColumnStep",50));
        SELF_TYPE=config.tuning.string("forces.selfType","mechMinigun");
        ENEMY_TYPE=config.tuning.string("forces.enemyType","c_mammothTank");
        FIXED_MAP=config.tuning.string("fixedMap","evaluate/resource/maps/环湖_单挑.tmx");
        if(MAX_SIDE<1)throw new IllegalArgumentException("invalid CASE1 forces.maxPerSide");
    }
    @Override public String id(){return "CASE1-duel";}
    @Override public int controlledTeam(){return SELF_TEAM;}
    /** CASE1's command surface; the case keeps the turn track, so MICRO_NEXT is filtered by track. */
    public static final com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command[] COMMANDS={
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_STATE,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_UNITS,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_UNIT,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_MAP,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_PATH,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_MOVE,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_ATTACK_MOVE,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_ATTACK,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_STOP,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_MODE,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_BATCH,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_BEGIN,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_NEXT,
            com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_HELP};
    @Override public MicroCommandProfile profile(MicroConfig c){return new MicroCommandProfile(c.track,COMMANDS);}
    @Override public MicroCase.TaskInfo taskInfo(String task){
        if(!task.matches("1_[12]_[1234]"))throw new IllegalArgumentException("task must be 1_<map 1|2>_<level 1|2|3|4>");
        return new MicroCase.TaskInfo(task.charAt(2)-'0',task.charAt(4)-'0',600,1200);
    }
    @Override public String helpCommand(){return com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliCommands.Command.MICRO_HELP.commandName();}
    /** CASE1 keeps both tracks (realtime and turns). */
    @Override public boolean requiresAgentRealtime(){return false;}
    @Override public boolean supportsHuman(){return true;}
    @Override public MicroSession session(MicroRuntime run,Map<String,Object> meta){return new Case1Session(run);}
    @Override public Path prepareMap(MicroConfig config,Path runDirectory)throws Exception {
        configure(config);
        if(config.mapType==2)return RwxCliTool.repoRoot().resolve(FIXED_MAP);
        generated=Case1Map.generate(config.seed,config.task);
        Path path=runDirectory.resolve("map.tmx");Case1Map.write(generated,path);return path;
    }
    /**
     * Team sizes for a level: a is fixed at 3, b follows the documented level relation
     * (3v2 / 3v3 / 3v4 / 3v5). Keeping this pure makes the baseline matrix auditable.
     */
    public static int[] counts(int level,int maxSide) {
        int a=Math.min(maxSide,3);
        int b=Math.min(maxSide,Math.max(1,a+level-2));
        return new int[]{a,b};
    }
    @Override public Map<String,Object> layout(MicroConfig config,GameEngine engine) {
        configure(config);
        Random random=new Random(config.seed^((long)config.task.hashCode()<<32));
        int[] counts=counts(config.level,MAX_SIDE);
        int a=counts[0],b=counts[1];
        List<Map<String,Object>> units=new ArrayList<>();
        List<Map<String,Object>> discarded=new ArrayList<>();
        List<Map<String,Object>> spawnPoints=new ArrayList<>();
        float[][] spawns=new float[2][];
        if(config.mapType==2) {
            List<float[]> selfCentres=new ArrayList<>(),enemyCentres=new ArrayList<>();
            for(BaseUnit unit:BaseUnit.bE) {
                String type=unit.getUnitType().getUnitTypeId();
                if(type.equals("commandCenter")&&unit.team!=null&&(unit.team.teamId==0||unit.team.teamId==1))
                    (unit.team.teamId==0?selfCentres:enemyCentres).add(new float[]{unit.posX,unit.posY});
                else if(unit.team==null||unit.team.teamId!=0&&unit.team.teamId!=1)
                    discarded.add(map("team",unit.team==null?null:unit.team.teamId,"type",type,"x",unit.posX,"y",unit.posY));
            }
            if(selfCentres.size()!=5||enemyCentres.size()!=5)
                throw new IllegalStateException("Lake map must contain five source centers on each side");
            // From here on exactly one centre per side is used, so take the pair that is closest to a
            // point reflection of each other through the map centre. The hand-made lake map's two base
            // clusters are not mirrored exactly; this picks the most symmetric pair it does offer.
            double centreX=engine.tileMap.tileCountX*10.0,centreY=engine.tileMap.tileCountY*10.0;
            double best=Double.MAX_VALUE;
            for(float[] self:selfCentres)for(float[] enemy:enemyCentres) {
                double dx=centreX*2-self[0]-enemy[0],dy=centreY*2-self[1]-enemy[1];
                if(dx*dx+dy*dy<best){best=dx*dx+dy*dy;spawns[0]=self;spawns[1]=enemy;}
            }
        } else {
            spawns[0]=new float[]{generated.ax()*20+10,generated.ay()*20+10};
            spawns[1]=new float[]{generated.bx()*20+10,generated.by()*20+10};
        }
        // One shared rotation for both sides: the enemy copy is negated instead of re-rolled, so the
        // two formations stay mirror images rather than drifting apart by an independent random phase.
        double phase=random.nextDouble()*Math.PI*2;
        long id=1000;
        for(int side=0;side<2;side++) {
            int count=side==0?a:b;
            float spawnX=spawns[side][0],spawnY=spawns[side][1];
            spawnPoints.add(map("team",side,"x",spawnX,"y",spawnY,
                    "sourceTeam",config.mapType==2?side:null));
            List<float[]> positions=clusterPositions(spawnX,spawnY,count,phase,side==SELF_TEAM?1:-1,
                    side==SELF_TEAM?UnitMovementType.OVER_CLIFF:UnitMovementType.LAND);
            positions.sort(Comparator.<float[]>comparingDouble(p->p[1]).thenComparingDouble(p->p[0]));
            for(int i=0;i<count;i++) units.add(map("id",id++,"alias",(side==0?"M":"E")+(i+1),"team",side,
                    "sourceTeam",config.mapType==2?side:null,"type",side==0?SELF_TYPE:ENEMY_TYPE,
                    "x",positions.get(i)[0],"y",positions.get(i)[1]));
        }
        Map<String,Object> result=map("a",a,"b",b,"units",units,"spawnPoints",spawnPoints);
        if(config.mapType==2){result.put("discardedUnits",discarded);result.put("deletedUnusedCenters",10-a-b);}
        if(generated!=null){result.put("generationRetries",generated.retries());result.put("regions",generated.regions());}
        return result;
    }

    /**
     * Places a side around one selected spawn point instead of spreading it over a fixed grid.
     * Both sides walk the same ring pattern, and the enemy offsets are negated, so the formations
     * are mirror images about their spawn points. Slots the unit's movement type cannot enter are
     * skipped; if the terrain is too cramped the spacing relaxes instead of failing the run.
     */
    private static List<float[]> clusterPositions(float x,float y,int count,double phase,int mirror,
            UnitMovementType movementType) {
        AiMapGraph graph=AiMapGraph.of(movementType);
        List<float[]> selected=new ArrayList<>();
        double spaced=SPAWN_CLUSTER_SPACING*0.95,relaxed=SPAWN_CLUSTER_SPACING*0.5;
        for(int pass=0;pass<3&&selected.size()<count;pass++) {
            double minDistance=pass==0?spaced:pass==1?relaxed:0;
            for(int ring=1;ring<=4&&selected.size()<count;ring++) {
                int slots=ring*6;
                for(int slot=0;slot<slots&&selected.size()<count;slot++) {
                    double angle=phase+Math.PI*2*slot/slots;
                    float px=(float)(x+Math.cos(angle)*SPAWN_CLUSTER_SPACING*ring*mirror);
                    float py=(float)(y+Math.sin(angle)*SPAWN_CLUSTER_SPACING*ring*mirror);
                    if(pass<2&&graph!=null&&!graph.passable(AiMapGraph.worldToTileX(px),AiMapGraph.worldToTileY(py)))continue;
                    if(minDistance>0&&selected.stream().anyMatch(o->Math.hypot(px-o[0],py-o[1])<minDistance))continue;
                    selected.add(new float[]{px,py});
                }
            }
        }
        if(selected.size()<count)
            throw new IllegalStateException("Could not place CASE1 clustered units near spawn");
        return selected;
    }
    @Override @SuppressWarnings("unchecked") public void setup(Map<String,Object> meta,GameEngine engine)throws Exception {
        for(BaseUnit unit:new ArrayList<>(BaseUnit.bE))unit.remove();
        GameObject.commitAndGetGameObjects(); BaseUnit.commitPendingUnitChanges();
        for(PlayerTeam team:PlayerTeam.getSortedTeams(true))if(team instanceof AIController)((AIController)team).canBuild=true;
        GameTeam self=new GameTeam(SELF_TEAM);self.teamName="Agent";self.teamColorId=0;self.credits=0;
        AIController enemy=new AIController(ENEMY_TEAM);enemy.teamName="CASE1";enemy.teamColorId=1;enemy.credits=0;
        enemy.isTeamLocked=true;enemy.teamPingTime=Case1EnemyStrategy.CODE;enemy.canBuild=false;
        engine.playerTeam=self;engine.networkEngine.localPlayerTeam=self;
        engine.tileMap.fogEnabled=false;engine.tileMap.fogPeriodicMaintenanceEnabled=false;engine.tileMap.fogRenderActive=false;
        engine.hasWonGame=false;engine.hasLostGame=false;engine.gameSpeed=1;engine.isStopped=false;engine.isPaused=false;
        engine.currentTick=0;engine.gameTimeMillis=0;
        for(Map<String,Object> spec:(List<Map<String,Object>>)meta.get("units")) {
            long id=((Number)spec.get("id")).longValue();engine.networkEngine.nextUnitId=id;
            UnitType type=UnitTypeEnum.getUnitTypeByName((String)spec.get("type"));
            if(type==null)throw new IllegalStateException("Case unit type is not loaded: "+spec.get("type"));
            BaseUnit raw=type.createUnitInstance();if(!(raw instanceof OrderableUnit unit))throw new IllegalStateException("Case unit is not orderable");
            if(unit.objectId!=id)throw new IllegalStateException("Unstable initial unit id");
            unit.setUnitTeam(((Number)spec.get("team")).intValue()==SELF_TEAM?self:enemy);
            unit.posX=((Number)spec.get("x")).floatValue();unit.posY=((Number)spec.get("y")).floatValue();
            unit.rotationSpeed=unit.team==self?0:180;unit.buildProgress=1;unit.currentHealth=unit.maxHealth;unit.shield=unit.unitEnergyMax;
            unit.isActive=false;unit.initializeAfterPlacement();PlayerTeam.c(unit);
            spec.put("maxHp",unit.maxHealth);spec.put("maxShield",unit.unitEnergyMax);
            List<Map<String,Object>> weapons=new ArrayList<>();
            for(int i=0;i<unit.getTechLevel();i++)if(unit.q(i)>0)weapons.add(map("index",i,"range",unit.m(),"damage",unit.q(i),
                    "reloadFrames",unit.b(i),"warmupFrames",unit.e(i),"warmupNoReset",unit.s(i),"reloadTransferFrames",-unit.t(i)));
            spec.put("weapons",weapons);spec.put("range",unit.m());
        }
        // The lake map must end with exactly the case units: no other teams, no spare centers.
        Set<Long> expected=new HashSet<>();
        for(Map<String,Object> spec:(List<Map<String,Object>>)meta.get("units"))expected.add(((Number)spec.get("id")).longValue());
        for(BaseUnit unit:new ArrayList<>(BaseUnit.bE))if(!expected.contains(unit.objectId))unit.remove();
        GameObject.commitAndGetGameObjects(); BaseUnit.commitPendingUnitChanges();engine.unitSpatialIndex.a();engine.pathfindingEngine.setupMapCosts(engine.tileMap, false);
        if(generated!=null&&!AiMapGraph.sameRegion(generated.ax()*20+10,generated.ay()*20+10,generated.bx()*20+10,generated.by()*20+10,UnitMovementType.LAND))
            throw new IllegalStateException("Generated spawn regions are not connected in the engine LAND path map");
    }
}
