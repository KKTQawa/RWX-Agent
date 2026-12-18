#!/usr/bin/env python3
"""用引擎自己的资料表生成 `百科.md`。

数值的唯一来源是 `rwx-query-unit` / `rwx-query-building`（`--json --detail`），
所以游戏改了数值，重跑一次就同步；手抄的百科一定会过期。

只能手工补的两类信息写在本文件顶部：
  * ATTACK —— 攻击方式的简短叫法（引擎只有 direct/area，说不出“喷火”“激光”）
  * ACTION_NAME —— 少数英文动作名的中文叫法（Surface/Dive/Deploy…）

    python gen-wiki.py --port-file <run>/port [--out ../百科.md]
"""
import argparse
import base64
import json
from pathlib import Path
import re
import socket
import sys

# ---------------------------------------------------------------- 手工资料表

# 攻击方式：引擎只给 direct/area，武器叫什么只能人写。缺省按 direct/area 兜底。
ATTACK = {
    "scout": "机炮", "ladybug": "机炮", "c_tank": "炮弹", "tankDestroyer": "穿甲弹",
    "mechGun": "机炮", "hoverTank": "机炮", "mechMinigun": "机枪", "mechFlame": "喷火",
    "mechLightning": "闪电", "mechLaser": "等离子", "plasmaTank": "等离子",
    "c_laserTank": "激光", "mechArtillery": "火炮", "c_artillery": "火炮",
    "heavyArtillery": "火炮", "heavyTank": "炮弹", "heavyHoverTank": "机炮",
    "megaTank": "炮弹", "c_mammothTank": "电击", "mechMissile": "防空导弹",
    "missileTank": "防空导弹", "mechHeavyMissile": "防空导弹", "mechBunker": "火炮",
    "c_experimentalTank": "范围炮击", "experimentalSpider": "激光",
    "experimentalHoverTank": "炮弹", "modularSpider": "模块炮塔",
    "combatEngineer": "机炮", "mechEngineer": "机炮", "experimentalGunship": "机炮",
    # 空军
    "c_interceptor": "导弹", "c_helicopter": "机炮", "gunShip": "火箭弹",
    "lightGunship": "机炮", "bomber": "炸弹", "amphibiousJet": "机炮",
    "missileAirship": "导弹", "fireBee": "导弹", "aaBeamGunship": "激光",
    "heavyInterceptor": "导弹", "experimentalDropship": "机炮",
    # 海军
    "gunBoat": "机枪", "battleShip": "舰炮", "missileShip": "导弹",
    "heavyMissileShip": "导弹", "heavyBattleship": "舰炮", "heavyAAShip": "防空导弹",
    "lightSub": "轻型鱼雷", "attackSubmarine": "鱼雷", "heavySub": "重型鱼雷",
    "nautilusSubmarine": "导弹", "experiementalCarrier": "舰炮 + 激光",
    # 防御与功能建筑
    "c_turret_t1": "炮弹", "c_turret_t2_gun": "机枪", "c_turret_t3_gun": "机枪",
    "c_turret_t1_artillery": "火炮", "c_turret_t2_artillery": "火炮",
    "c_turret_t2_flame": "喷火", "c_turret_t1_lightning": "闪电",
    "c_turret_t2_lightning": "闪电", "c_antiAirTurret": "防空炮",
    "c_antiAirTurretT2": "防空导弹", "c_antiAirTurretT3": "防空导弹",
    "antiAirTurretFlak": "高射炮", "laserDefence": "激光拦截",
    "commandCenter": "机炮", "nukeLauncherC": "核弹",
}

# 少数动作只有英文名，或名字是空的。
ACTION_NAME = {
    "Surface": "上浮", "Dive": "下潜", "Deploy": "部署", "Undeploy": "收起",
    "Launch scout bot": "发射侦察机器人", "Cancel": "取消",
    # 引擎里只有中文显示名、但含义需要保留的动作
    "卸下单位": "卸下单位", "取消": "取消", "建立反核装置": "建造反核装置",
}
ACTION_BY_ID = {
    "nautilusSubmarineLand_11": "上岸",
    "mechBunkerDeployed_0": "部署", "mechBunkerDeployed0": "部署",
}

# 动作类型 → 中文动词（只在动作本身没有名字时用）。
ACTION_KIND = {
    "produce": "生产", "build": "建造", "upgrade": "升级", "strike": "打击",
    "transform": "变形", "setRally": "设置集结点", "reclaim": "回收",
    "cbuildAntiNuke": "建造反核装置", "buildNuke": "建造核弹",
    "buildAntiNuke": "建造反核弹", "cancel": "取消", "action": "动作",
}

# 引擎内部动作（动画/模块槽/形态提示），不是玩家能按的按钮。
ACTION_BLOCK = {"Blink", "Add blink", "Afterburn", "Fly", "Dance", "Attack",
                "[ Build ]", "[", "flying", "Fire"}

# 只有这些 kind 才是对局里真有意义的按钮；其余是引擎内部的动画/槽位动作。
KEEP_KINDS = {"upgrade", "produce", "build", "transform", "strike", "setRally",
              "reclaim", "cbuildAntiNuke", "buildNuke", "buildAntiNuke", "cancel"}
# 形态切换类动作虽然 kind=produce，但不是“生产”，算能力。
FORM_ACTIONS = {"Surface", "Dive", "Deploy", "Undeploy", "降级"}

# 重名实体：中文/英文都撞名时补的区分后缀。
NAME_FIX = {
    "fabricatorT1": ("资源制造仪 T1", "Fabricator T1"),
    "fabricatorT2": ("资源制造仪 T2", "Fabricator T2"),
    "fabricatorT3": ("资源制造仪 T3", "Fabricator T3"),
    "extractorT1": ("资源抽取器 T1", "Extractor T1"),
    "extractorT2": ("资源抽取器 T2", "Extractor T2"),
    "extractorT3": ("资源抽取器 T3", "Extractor T3"),
    "extractorT3_overclocked": ("资源抽取器（超频）", "Extractor (Overclocked)"),
    "extractorT3_reinforced": ("资源抽取器（强化）", "Extractor (Reinforced)"),
    "c_turret_t1_artillery": ("火炮", "Artillery (Turret)"),
    "c_artillery": ("自行火炮", "Artillery (Vehicle)"),
    "laboratory": ("实验室", "Laboratory"),
}

SECTIONS = [
    ("陆地", ("陆地攻击单位",)),
    ("空军", ("空军攻击单位",)),
    ("海军", ("海军攻击单位",)),
    ("运输", ("运输单位",)),
    ("工程", ("工程单位",)),
    ("实验", ("实验单位",)),
    ("生产建筑", ("生产建筑",)),
    ("防御", ("防御炮塔", "防御建筑")),
    ("经济", ("经济建筑",)),
    ("核", ("核设施",)),
    ("其他", ("其他",)),
]
TARGET_TEXT = {"air": "空", "ground": "地", "sea": "海"}


# ---------------------------------------------------------------- 引擎查询

def call(port, command, *arguments):
    encoded = ",".join(base64.b64encode(a.encode()).decode() for a in arguments)
    payload = command + "\t" + encoded
    with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
        connection.settimeout(30)
        connection.sendall((payload + "\n").encode("utf-8"))
        connection.shutdown(socket.SHUT_WR)
        chunks = []
        while True:
            chunk = connection.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
    return b"".join(chunks).decode("utf-8").split("\n\n<rwx-alerts")[0].rstrip("\r\n")


def json_call(port, command, *arguments):
    text = call(port, command, *arguments)
    if text.startswith("error:") or not text.lstrip().startswith(("{", "[")):
        return None
    data = json.loads(text)
    if isinstance(data, dict):
        data.pop("alerts", None)
    return data


def collect(port):
    rows = []
    for line in call(port, "rwx-query-unit").splitlines():
        parts = [cell.strip() for cell in line.split("|")]
        if len(parts) == 3 and parts[0] != "id":
            rows.append((parts[0], parts[2]))
    entities = []
    for entity_id, categories in rows:
        data = json_call(port, "rwx-query-unit", "--name", entity_id, "--json", "--detail")
        if data is None:
            data = json_call(port, "rwx-query-building", "--name", entity_id, "--json", "--detail")
        if data is None:
            print("warning: no definition for", entity_id, file=sys.stderr)
            continue
        data["_categories"] = categories
        entities.append(data)
    return entities


# ---------------------------------------------------------------- 取词

def names(entity):
    fixed = NAME_FIX.get(entity["id"])
    zh = fixed[0] if fixed else (entity.get("name_zh") or entity.get("name") or entity["id"])
    en = fixed[1] if fixed else (entity.get("name") or "")
    return tidy_name(zh), tidy_name(en)


def section_of(categories):
    for title, keys in SECTIONS:
        if any(key in categories for key in keys):
            return title
    return "其他"


def hp_text(entity):
    hp = entity.get("hp") or {}
    health = hp.get("max")
    shield = hp.get("shield")
    if not health:
        return "—"
    text = f"{health:g}"
    if shield:
        text += f" / {shield:g}"
    return text


def attack_text(entity):
    if not entity.get("weapon"):
        return "—"
    name = ATTACK.get(entity["id"])
    if name:
        return name
    return "范围伤害" if (entity["weapon"].get("damageKind") == "area") else "直射"


def damage_text(entity):
    weapon = entity.get("weapon") or {}
    if weapon.get("damage") is None:
        # 模块化蜘蛛的武器取决于装了什么模块，射程固定、伤害不固定。
        if weapon.get("range") is not None:
            return f"视模块 / {weapon['range']:g} 格"
        return "—"
    text = f"{weapon['damage']:g}"
    if weapon.get("range") is not None:
        text += f" / {weapon['range']:g} 格"
    if weapon.get("damageKind") == "area":
        text += "（范围）"
    # 高攻速武器单发伤害很小（火焰喷射器 4），补上间隔才不会被误读。
    if weapon.get("reload") is not None:
        text += f" · {weapon['reload']:g}s/发"
    return text


def target_text(entity):
    targets = (entity.get("weapon") or {}).get("targets") or []
    if not targets:
        return "—"
    return "".join(TARGET_TEXT.get(t, t) for t in targets)


def tidy_name(value):
    """引擎里有些名字带 "T2 - 前缀"，统一成 " patriot T2" 这种读起来顺的写法。"""
    text = (value or "").strip().replace("T-1", "T1").replace("T-2", "T2").replace("T-3", "T3")
    match = re.match(r"^T(\d)\s*-\s*(.+)$", text)
    if match:
        return f"{match.group(2).strip()} T{match.group(1)}"
    match = re.match(r"^(.+?)\s*-\s*T(\d)$", text)
    if match:
        return f"{match.group(1).strip()} T{match.group(2)}"
    return text


def keep_action(action):
    kind = action.get("kind") or ""
    name = (action.get("name") or "").strip()
    if name in ACTION_BLOCK:
        return False
    # 名字就是内部 kind 的是引擎的别名条目（buildNuke / buildAntiNuke），
    # 真正的按钮已经单独列出，重复会让人以为有两个按钮。
    if name and name == kind:
        return False
    if kind in KEEP_KINDS:
        return True
    if name in ACTION_NAME:
        return True
    # 有中文显示名说明是给玩家看的按钮；纯英文名的基本都是引擎内部动作。
    return any(ord(ch) > 127 for ch in name)


def action_label(action):
    kind = action.get("kind") or ""
    name = (action.get("name") or "").strip()
    label = ACTION_NAME.get(name, name)
    if not label:
        label = ACTION_BY_ID.get(action.get("id") or "") or ACTION_KIND.get(kind, kind)
    # 显示名就是内部 id 时（buildNuke 这类）改用中文动词。
    if name and name == kind:
        label = ACTION_KIND.get(kind, kind)
    label = tidy_name(label)
    cost = action.get("cost")
    return f"{label} {cost:g}" if cost else label


def action_summary(entity):
    """表格里的一格：只写能力，不铺开细节。"""
    parts = []
    upgrades = 0
    builds = 0
    produces = 0
    for action in entity.get("actions") or []:
        if not keep_action(action):
            continue
        kind = action.get("kind")
        name = (action.get("name") or "").strip()
        if kind == "upgrade":
            upgrades += 1
        elif kind == "build":
            builds += 1
        elif kind == "produce" and name not in FORM_ACTIONS:
            produces += 1
        else:
            label = action_label(action)
            if label not in parts:
                parts.append(label)
    if upgrades:
        parts.append(f"升级 ×{upgrades}")
    if builds:
        parts.append(f"建造 {builds} 项")
    if produces:
        parts.append(f"生产 {produces} 种")
    capacity = transport_capacity(entity)
    if capacity:
        parts.append(f"运输 {capacity}")
    return "、".join(parts) if parts else "—"


def transport_capacity(entity):
    for feature in entity.get("features") or []:
        match = re.search(r"运输容量\s*(\d+)", feature)
        if match:
            return match.group(1)
    return None


def source_text(entity, by_id):
    source = entity.get("from")
    if not source:
        return "—"
    if isinstance(source, list):
        source = "/".join(source)
    parts = []
    for factory in str(source).split("/"):
        entry = by_id.get(factory)
        parts.append(tidy_name(names(entry)[0]) if entry else tidy_name(factory))
    return "/".join(parts)


def placement_text(entity):
    placement = entity.get("placement")
    if not placement:
        return "—"
    return placement.replace(" footprint", "").replace("resource pool only, ", "仅资源池, ")


# ---------------------------------------------------------------- 生成

def unit_table(entities, by_id):
    lines = ["| 名称 | 英文 | 价格 | 血量/护盾 | 攻击 | 伤害/射程 | 目标 | 来源 | 动作 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for entity in sorted(entities, key=lambda item: ((item.get("cost") or {}).get("credits") or 0,
                                                     names(item)[0])):
        zh, en = names(entity)
        if "实验单位" in entity["_categories"] and section_of(entity["_categories"]) != "实验":
            zh += " ★"
        cost = (entity.get("cost") or {}).get("credits")
        lines.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            zh, en, "—" if cost is None else f"{cost:g}", hp_text(entity), attack_text(entity),
            damage_text(entity), target_text(entity), source_text(entity, by_id), action_summary(entity)))
    return lines


def building_table(entities, by_id):
    lines = ["| 名称 | 英文 | 价格 | 血量/护盾 | 攻击 | 伤害/射程 | 目标 | 占地 | 动作 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for entity in sorted(entities, key=lambda item: ((item.get("cost") or {}).get("credits") or 0,
                                                     names(item)[0])):
        zh, en = names(entity)
        cost = (entity.get("cost") or {}).get("credits")
        lines.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            zh, en, "—" if cost is None else f"{cost:g}", hp_text(entity), attack_text(entity),
            damage_text(entity), target_text(entity), placement_text(entity), action_summary(entity)))
    return lines


PRODUCE_ID = re.compile(r"[bu]_([A-Za-z0-9_]+?)(?:_\d+)?$")


def produced_name(action, by_id):
    """建造/生产动作的 id 里带目标单位 id（b_extractorT1、u_builder），用它取规范名。"""
    match = PRODUCE_ID.search(action.get("id") or "")
    if not match:
        return ""
    candidate = by_id.get(match.group(1))
    return tidy_name(names(candidate)[0]) if candidate else ""


def upgrade_target(action, by_id):
    """升级动作的 id 形如 <目标id>_<序号>，取最长匹配，避免 c_turret_t1 吃掉 c_turret_t1_lightning。"""
    raw = action.get("id") or ""
    best = None
    for candidate_id, candidate in by_id.items():
        if raw == candidate_id or raw.startswith(candidate_id + "_"):
            if best is None or len(candidate_id) > len(best[0]):
                best = (candidate_id, candidate)
    return names(best[1])[0] if best else ""


def detailed_actions(entity, by_id):
    """一个建筑/单位的完整动作清单：逐条列举，含费用。"""
    other, upgrades, builds, produces = [], [], [], []
    for action in entity.get("actions") or []:
        if not keep_action(action):
            continue
        kind = action.get("kind")
        name = (action.get("name") or "").strip()
        label = action_label(action)
        # 建造/生产的目标名以实体规范名为准（动作 id 里带目标 id），避免“资源抽取器”
        # 这类重名条目分不清是 T1 还是 T3。
        if kind in ("build", "produce"):
            target = produced_name(action, by_id)
            if target:
                cost = action.get("cost")
                label = f"{target} {cost:g}" if cost else target
        if kind == "upgrade":
            target = upgrade_target(action, by_id)
            upgrades.append(label + (f" → {target}" if target else ""))
        elif kind == "build":
            builds.append(label)
        elif kind == "produce" and name not in FORM_ACTIONS:
            produces.append(label)
        else:
            other.append(label)

    parts = []
    if other:
        parts.append("、".join(dict.fromkeys(other)))
    if upgrades:
        parts.append("升级：" + "；".join(dict.fromkeys(upgrades)))
    if builds:
        parts.append("建造：" + "、".join(dict.fromkeys(builds)))
    if produces:
        parts.append("生产：" + "、".join(dict.fromkeys(produces)))
    capacity = transport_capacity(entity)
    if capacity:
        parts.append(f"运输容量 {capacity}")
    return "；".join(parts) if parts else "无按钮"


def render(entities):
    by_id = {entity["id"]: entity for entity in entities}
    buckets = {}
    for entity in entities:
        buckets.setdefault(section_of(entity["_categories"]), []).append(entity)

    out = ["# 游戏百科", "",
           "一局里真正用到的只有这些：**价格、血量（含护盾）、伤害与射程、能打谁、能做什么**。",
           "",
           "数据直接来自引擎资料表，改动数值后重新生成即可。读表约定：", "",
           "- **价格**：credits。**血量/护盾**：`生命 / 护盾`；护盾先被打掉，多数单位没有。",
           "- **伤害/射程**：单发伤害、射程（1 格 = 20 世界单位）与开火间隔；`（范围）` 表示溅射。",
           "- **目标**：`空`= 对空、`地`= 对地、`海`= 对海/潜艇。",
           "- **★**：实验单位（贵、慢、强）。",
           "- **英文**：游戏内显示名，中文名认不出时用它对照。",
           ""]

    out += ["## 通用操作", "",
            "| 操作 | 效果 |", "|---|---|",
            "| 左键单击 | 选中单位或建筑；点空地取消选中 |",
            "| 左键双击 | 选中画面内同类单位 |",
            "| 左键按住拖动 | 平移画面 |",
            "| 右键单击 | 移动、攻击该点；选中工厂时为设置集结点 |",
            "| 右键双击 | 攻击移动（边走边打） |",
            "| 空格 | 取消所有选中 |",
            "| `Ctrl` + 数字 | 把选中编成该队 |",
            "| 数字 | 选中该队 |",
            "| `U` | 升级选中的建筑（只有一个升级分支时） |",
            "| `G` + 左键点目标 | 守护该单位 |",
            "| `S` | 停止当前行动 |",
            "| `P` + 依次点若干点 | 循环巡逻 |",
            "| 滚轮 | 缩放画面 |",
            "",
            "面板里的按钮左上角印着字母，按该字母即执行；一条命令面板放不下时用滚轮上下翻。",
            ""]

    for title, _ in SECTIONS:
        items = buckets.get(title)
        if not items:
            continue
        is_building = title in ("生产建筑", "防御", "经济", "核", "其他")
        out += [f"## {title}", ""]
        out += building_table(items, by_id) if is_building else unit_table(items, by_id)
        out.append("")

    out += ["## 建筑动作逐个列举", "",
            "同一栋建筑的每个按钮都在下面列出，括号里是费用。", ""]
    buildings = [entity for entity in entities
                 if (entity.get("kind") or {}).get("role") == "building"]
    for entity in sorted(buildings, key=lambda item: names(item)[0]):
        zh, en = names(entity)
        actions = detailed_actions(entity, by_id)
        out.append(f"- **{zh}**（{en}）：{actions}")
    out.append("")

    def has_visible_action(entity):
        return any(keep_action(action) for action in entity.get("actions") or [])

    specials = [entity for entity in entities
                if (entity.get("kind") or {}).get("role") != "building"
                and (has_visible_action(entity) or entity.get("builds")
                     or transport_capacity(entity))]
    if specials:
        out += ["## 单位动作", "", "只列有按钮或有载具能力的单位，其余单位只有移动/停止/攻击。", ""]
        for entity in sorted(specials, key=lambda item: names(item)[0]):
            zh, en = names(entity)
            out.append(f"- **{zh}**（{en}）：{detailed_actions(entity, by_id)}")
        out.append("")

    out += ["## 备注", "",
            "- 潜艇里只有 `潜水艇` 与 `鹦鹉螺号` 有上浮/下潜按钮，其余潜艇会自动上浮对空。",
            "- 运输：先选中运输单位，把要装载的单位点上去；卸下用面板里的「卸下单位」按钮。",
            "- 建筑只能造在允许的地形上；`资源抽取器` 只能建在资源池，其余看占地。",
            "",
            "## 维护", "",
            "本文由 `tools/gen-wiki.py` 从引擎资料表生成，**不要手改数字**：改了游戏数值就重新生成。",
            "生成器里有两张只能人写的小表 —— **攻击方式**（引擎只有 direct/area，说不出「喷火」「激光」）",
            "和**个别动作的中文名**（Surface/Dive/Deploy 等）。重新生成后必须人工核一遍这两列，",
            "以及新增单位是否被归到了正确的小节。", ""]
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port-file", required=True)
    parser.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "evaluate" / "CUA" / "百科.md"))
    opts = parser.parse_args()
    port = int(Path(opts.port_file).read_text(encoding="ascii").strip())
    entities = collect(port)
    text = render(entities)
    Path(opts.out).write_text(text, encoding="utf-8")
    print(f"wrote {opts.out} ({len(text)} chars, {len(entities)} entities)")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
