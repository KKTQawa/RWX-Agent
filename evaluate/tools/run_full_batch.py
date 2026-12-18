#!/usr/bin/env python3
"""Run the 12-map full-match batch for one harness, unattended.

Each slot: start the managed run with `-Map` (only that .tmx is copied into
`<run>\\mods\\maps`), prepare the lobby to the draft's spawn preset, drive the
harness with a per-run prompt, then collect → score.

    python evaluate/tools/run_full_batch.py --dry
    python evaluate/tools/run_full_batch.py --parallel 6 --only 方岛战争
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(r"X:\game\RWX")
RUNS = Path(r"X:\game\RWX-multiagent")
CLI = ROOT / "agent-operation" / "tools" / "rwx-cli.py"
NODE = r"C:\nvm4w\nodejs\node.exe"
PI = r"A:\nodejs\node_modules\@earendil-works\pi-coding-agent\dist\bundle\cli.js"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
LOCK = threading.Lock()

# (tmx 基名, 展示名候选, 我方位, 对手位或 None=2p 不管)
# 出生点按 agent-operation/other/selected_maps.txt 的草稿：未标明的默认 1-2 3-4 5-6…，
# 1v1 取第一对；岩浆岛(去岛)4p 草稿是 1-4 2-3，取 1 vs 4。
MAPS = [
    # 4p 及以上先起：出生点要按草稿核对，先跑能看到提示词
    ("岩浆岛(去岛)4p", ["岩浆岛(去岛)4p", "岩浆岛4p", "岩浆岛(去岛)"], 1, 4),
    ("十字路口6p", ["十字路口6p"], 1, 2),
    ("10p环湖绝对平衡", ["10p环湖绝对平衡"], 1, 2),
    ("火山(去岛)(8p)", ["火山(去岛)(8p)", "火山 (8p)", "火山(8p)"], 1, 2),
    ("[2]方岛战争", ["[2]方岛战争", "方岛战争"], 1, 2),
    ("Whale_[2p]_[By Tstis]", ["Whale [2p] [By Tstis]", "Whale_[2p]_[By Tstis]"], 1, 2),
    ("火桥F", ["火桥F"], 1, 2),
    ("2p_Odas_byTeoshebo", ["2p Odas byTeoshebo", "2p_Odas_byTeoshebo"], 1, 2),
    ("2p三岔路口", ["2p三岔路口"], 1, 2),
    ("2p_Mainkheim_byTeoshebo", ["2p Mainkheim byTeoshebo", "2p_Mainkheim_byTeoshebo"], 1, 2),
    ("Remmy_world_[2p]_[By Tstis]", ["Remmy world [2p] [By Tstis]", "Remmy_world_[2p]_[By Tstis]"], 1, 2),
    ("岩浆对峙2p", ["岩浆对峙2p"], 1, 2),
]


HARNESS = {
    "pi": dict(cmd=[NODE, PI, "--provider", "opencode-go", "--model", "deepseek-v4.1-flash",
                    "--thinking", "high", "--print"],
               stamp=["-Tool", "Pi", "-Provider", "opencode-go", "-Model", "deepseek-v4.1-flash",
                      "-Thinking", "high"]),
}


def log(msg: str) -> None:
    with LOCK:
        print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def sh(cmd, timeout=None, cwd=None):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=ENV, timeout=timeout, cwd=cwd)


def cli(run: Path, *args, timeout=90):
    return sh([sys.executable, str(CLI), "--port-file", str(run / "port"), "--timeout",
               str(min(timeout, 60)), *args], timeout=timeout + 15)


def wait_ready(run: Path, seconds: int) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if (run / "port").is_file():
            r = cli(run, "rwx-ping", timeout=30)
            if r.returncode == 0:
                return True
        time.sleep(2)
    return False


PLAYER_RE = re.compile(r"^(?P<name>.+?) \| 阵营 (?P<team>\w) \| 出生点 (?P<spawn>\d+)")


def players(run: Path) -> list[dict]:
    out = cli(run, "rwx-battleroom-show", "--player").stdout or ""
    return [m.groupdict() for m in map(PLAYER_RE.match, out.splitlines()) if m]


def prepare_lobby(run: Path, cands: list[str], me: int, foe: int | None) -> str:
    """选址 → income 2 → 只留一个 AI 并放到草稿出生点 → 自检。返回当前地图名。"""
    cli(run, "rwx-skirmish")
    picked = None
    for name in cands:
        r = cli(run, "rwx-battleroom-select-map", "--name", name)
        if r.returncode == 0 and "error" not in (r.stdout or ""):
            picked = name
            break
    if not picked:
        raise RuntimeError(f"没有可选中的地图：{cands}")
    cli(run, "rwx-battleroom-settings", "--income", "2")
    # 先只留对面阵营的 AI：踢掉和我同阵营的，避免开局变成同队打自己。
    mine_team = next((p["team"] for p in players(run) if "AI" not in p["name"]), "A")
    for _ in range(4):
        ps = players(run)
        bad = [p for p in ps if "AI" in p["name"] and p["team"] == mine_team]
        if not bad:
            break
        cli(run, "rwx-battleroom-set-player", "--player", bad[0]["name"], "--kick")
    ais = [p for p in players(run) if "AI" in p["name"]]
    if not ais:
        cli(run, "rwx-battleroom-add-ai", "--difficulty", "medium")
        ais = [p for p in players(run) if "AI" in p["name"]]
    if not ais:
        raise RuntimeError("加不上 AI 对手")
    ai = ais[0]
    if int(ai["spawn"]) != foe:
        r = cli(run, "rwx-battleroom-set-player", "--player", ai["name"], "--move", str(foe))
        if r.returncode != 0:
            raise RuntimeError(f"对手挪到出生点 {foe} 失败：{(r.stdout or r.stderr)[:80]}")
    # 挪位后阵营可能被自动重排，同队就明确切到另一边。
    ai = [p for p in players(run) if "AI" in p["name"]][0]
    if ai["team"] == mine_team:
        other = "B" if mine_team == "A" else "A"
        cli(run, "rwx-battleroom-set-player", "--player", ai["name"], "--switch", other)
    ps = players(run)
    mine = [p for p in ps if "AI" not in p["name"]]
    ais = [p for p in ps if "AI" in p["name"]]
    if len(ps) != 2 or not mine or not ais:
        raise RuntimeError(f"房间不是 2 人：{[p['name'] for p in ps]}")
    if int(mine[0]["spawn"]) != me:
        cli(run, "rwx-battleroom-set-player", "--player", mine[0]["name"], "--move", str(me))
        mine = [p for p in players(run) if "AI" not in p["name"]]
    ps = players(run)
    mine = [p for p in ps if "AI" not in p["name"]][0]
    ai = [p for p in ps if "AI" in p["name"]][0]
    if (int(mine["spawn"]), int(ai["spawn"])) != (me, foe):
        raise RuntimeError(f"出生点不符：我 {mine['spawn']} 对手 {ai['spawn']}（要 {me} vs {foe}）")
    if mine["team"] == ai["team"]:
        raise RuntimeError(f"同阵营：{mine['team']}")
    # 用房间显示的图名（可能和 tmx 基名不同），提示词里写的必须是 agent 在大厅看到的名字。
    out = cli(run, "rwx-battleroom-show", "--currentMap").stdout or ""
    m = re.search(r"当前地图：(.+)", out)
    return m.group(1).strip() if m else picked


def write_prompt(run: Path, name: str, mapname: str, me: int, foe: int | None) -> Path:
    text = (ROOT / "agent-operation" / "prompt_single.md").read_text(encoding="utf-8")
    text = text.replace("X:\\\\game\\\\RWX-multiagent\\\\run-0012", str(run))
    text = text.replace("{{RUN}}", str(run))
    seat = f"你({me}号位) vs 1 个 AI medium({foe}号位)" if foe else f"你({me}号位) vs 1 个 AI medium"
    text = re.sub(r"\* 地图 '[^']*'；income x2", f"* 地图 '{mapname}'；income x2", text)
    text = re.sub(r"\* 1v1：[^\n]*", f"* 1v1：{seat}", text)
    text = text.replace(
        "2. 按照要求配置房间，开始前用 `rwx-battleroom-show`",
        "2. 房间已由评测方按草稿配好（地图、income x2、双方出生点见上）；先用 "
        "`rwx-battleroom-show --player --currentMap --settings` 核对，不符再自己修正，"
        "然后 `rwx-battleroom-start --record`")
    p = RUNS / f"{name}.prompt.md"
    p.write_text(text, encoding="utf-8", newline="\n")
    return p


DONE_FILE = RUNS / "pw-done.txt"


def done_set() -> set:
    if not DONE_FILE.is_file():
        return set()
    return {line.strip() for line in DONE_FILE.read_text(encoding="utf-8").splitlines() if line.strip()}


def run_slot(harness: str, slot: tuple, dry: bool) -> str:
    tmx, cands, me, foe = slot
    if tmx in done_set():
        return f"{tmx} SKIP: already collected"
    spec = HARNESS[harness]
    name = "pw-" + re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", tmx).strip("-")
    run = RUNS / name
    if run.exists():
        return f"{name} SKIP: directory exists"
    if dry:
        return f"{name} DRY {tmx} seat={me}vs{foe}"
    log(f"{name} launch ({tmx})")
    launcher = subprocess.Popen(
        ["pwsh", "-NoProfile", "-Command",
         f"Set-Location X:\\game\\RWX; .\\agent-operation\\server\\start-evaluation-run.ps1 "
         f"-Run {run} -Map '{tmx}'"],
        stdout=(RUNS / f"{name}.launch.log").open("w", encoding="utf-8"), stderr=subprocess.STDOUT)
    if not wait_ready(run, 150):
        launcher.kill()
        return f"{name} FAIL: game never answered rwx-ping"
    try:
        mapname = prepare_lobby(run, cands, me, foe)
    except Exception as error:
        launcher.kill()
        return f"{name} FAIL lobby: {error}"
    log(f"{name} lobby ready: {mapname} {me} vs {foe}")
    prompt = write_prompt(run, name, mapname, me, foe)

    started = time.time()
    try:
        agent = subprocess.run(spec["cmd"], input=prompt.read_text(encoding="utf-8"),
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=ENV, timeout=4200, cwd=str(ROOT))
        out = (agent.stdout or "") + "\n" + (agent.stderr or "")
    except subprocess.TimeoutExpired as error:
        out = (error.stdout or "") + "\n[timeout]"
    (RUNS / f"{name}.agent.log").write_text(out, encoding="utf-8", errors="replace")
    log(f"{name} agent done in {time.time() - started:.0f}s")

    # 对局没结束就别无限等：先投降再退出，材料照收（结局记 defeat）。
    for waited in range(0, 900, 15):
        if launcher.poll() is not None:
            break
        time.sleep(15)
    else:
        log(f"{name} still running after agent exit → surrender")
        cli(run, "rwx-game-surrender")
        time.sleep(10)
        cli(run, "rwx-exit")
    try:
        launcher.wait(timeout=900)
    except subprocess.TimeoutExpired:
        launcher.kill()
        return f"{name} FAIL: game never exited"

    c = sh(["pwsh", "-NoProfile", "-Command",
            f"Set-Location X:\\game\\RWX; .\\agent-operation\\server\\collect-evaluation-run.ps1 "
            f"-Run {run} -Tool Pi -Provider opencode-go -Model deepseek-v4.1-flash -Thinking high -Apply"],
           timeout=1800)
    (RUNS / f"{name}.collect.log").write_text((c.stdout or "") + (c.stderr or ""), encoding="utf-8")
    if c.returncode != 0:
        return f"{name} FAIL collect: {((c.stdout or '') + (c.stderr or ''))[-200:]}"
    line = [l for l in (c.stdout or "").splitlines() if "→" in l or "->" in l]
    with DONE_FILE.open("a", encoding="utf-8") as fh:
        fh.write(tmx + "\n")
    log(f"{name} collected")
    return f"{name} OK {line[-1][:120] if line else ''}"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--harness", default="pi")
    ap.add_argument("--parallel", type=int, default=6)
    ap.add_argument("--only", default="", help="只跑名字里含该子串的地图")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    slots = [m for m in MAPS if not args.only or args.only in m[0]]
    log(f"plan: {len(slots)} matches, parallel {args.parallel}")
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:
        for line in pool.map(lambda s: run_slot(args.harness, s, args.dry), slots):
            print(" ", line, flush=True)


if __name__ == "__main__":
    main()
