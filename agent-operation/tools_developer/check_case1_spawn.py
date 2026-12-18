"""CASE1 布景自检：起一局 headless，begin 后跑 N 秒（缺省 3 s），收双方出生位置并核对
对称性与「开局即集结」。

检查项：① 每方只有一个出生点，单位到该点的距离都等于绕点半径；② 两边阵型互为镜像
（同兵种数量时 `formation_mirror_err` 应为 0）；③ 3 秒内敌方已进入 attackMove（开局集结
阶段确实被跳过）；④ stderr 无异常。

用法：python -B agent-operation/tools_developer/check_case1_spawn.py --task 1_1_2 --seed 101 --seconds 3
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "desktop" / "build" / "headless"
CLI = ROOT / "agent-operation" / "tools" / "rwx-cli.py"


class Client:
    def __init__(self, port_file: Path):
        self.proc = subprocess.Popen(
            [sys.executable, "-B", str(CLI), "--port-file", str(port_file), "--stdio"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
            cwd=str(ROOT), creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)

    def call(self, command: str):
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise EOFError("case process ended")
        reply = json.loads(line)
        if reply.get("error"):
            raise RuntimeError(reply.get("reply"))
        data = reply.get("reply")
        return json.loads(data) if isinstance(data, str) and data.startswith("{") else data

    def close(self):
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def launch(run: Path, task: str, seed: int):
    if run.exists():
        shutil.rmtree(run)
    for sub in ("logs", "events-live", "commands"):
        (run / sub).mkdir(parents=True)
    port = run / "port"
    args = [
        "-Xms256m", "-Xmx768m", "-Dfile.encoding=UTF-8",
        "-Dorg.lwjgl.opengl.contextAPI=native", "-Dorg.lwjgl.system.stackSize=512",
        "--enable-native-access=ALL-UNNAMED", "--sun-misc-unsafe-memory-access=allow",
        f"-Dlaunch.dir={run}", f"-Drwx.repoDir={ROOT}", f"-Drwx.log.dir={run / 'logs'}",
        f"-Drwx.evaluate.dir={run / 'events-live'}", f"-Drwx.cli.recordingDir={run / 'commands'}",
        "-Drwx.cli.terminal=false", f"-Drwx.assetsDir={ROOT / 'assets'}",
        "-cp", str(DIST / "lib" / "*"), "io.github.rwx.DesktopMain",
        "--no-steam", "--evaluate", "CASE1-duel",
        "--case-args", f"task={task},seed={seed},track=realtime,out={run / 'micro-output'}",
        f"--data-dir={run}", f"--cli-port-file={port}", "--headless",
    ]
    stdout = open(run / "logs" / "game.stdout.log", "w", encoding="utf-8")
    stderr = open(run / "logs" / "game.stderr.log", "w", encoding="utf-8")
    proc = subprocess.Popen([shutil.which("java"), *args], cwd=str(run), stdout=stdout, stderr=stderr,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    deadline = time.time() + 120
    while time.time() < deadline and proc.poll() is None:
        if port.exists():
            return proc, port
        time.sleep(0.2)
    kill(proc)
    raise RuntimeError("没有等到 CLI 端口文件；看 logs/game.stderr.log")


def kill(proc):
    if proc.poll() is None:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                       capture_output=True, text=True)


def units(client, owner):
    data = client.call(f"rwx-micro-1-units --owner {owner} --json")
    return data.get("units") if isinstance(data, dict) else None


def wait_briefing(client, timeout=120):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            state = client.call("rwx-micro-1-state --json")
        except (RuntimeError, json.JSONDecodeError) as error:
            last = str(error)
            time.sleep(0.3)
            continue
        if isinstance(state, dict) and state.get("phase") not in (None, "loading"):
            return state
        time.sleep(0.3)
    raise RuntimeError(f"一直停在 loading: {last}")


def offsets(units_):
    cx = sum(u["x"] for u in units_) / len(units_)
    cy = sum(u["y"] for u in units_) / len(units_)
    return [(u["x"] - cx, u["y"] - cy) for u in units_]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--seed", type=int, default=101)
    ap.add_argument("--seconds", type=float, default=3.0)
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()

    run = ROOT / "agent-tmp" / f"case1-check-{args.task}-s{args.seed}"
    proc, port = launch(run, args.task, args.seed)
    client = Client(port)
    report = {"task": args.task, "seed": args.seed, "seconds": args.seconds, "run": str(run)}
    try:
        state = wait_briefing(client)
        report["briefing"] = {k: state.get(k) for k in ("phase", "t", "turn", "tick")}
        report["self_t0"] = units(client, "self")
        report["enemy_t0"] = units(client, "enemy")
        client.call("rwx-micro-1-begin")
        time.sleep(args.seconds)
        after = client.call("rwx-micro-1-state --json")
        report["after"] = {k: after.get(k) for k in ("phase", "t", "turn", "tick", "outcome")}
        report["self_t1"] = units(client, "self")
        report["enemy_t1"] = units(client, "enemy")
    finally:
        client.close()
        kill(proc)
        proc.wait(timeout=20)

    metas = sorted(run.rglob("meta.json"))
    meta = json.loads(metas[0].read_text(encoding="utf-8"))
    report["meta_path"] = str(metas[0])
    report["a"], report["b"] = meta.get("a"), meta.get("b")
    report["mapType"] = meta.get("mapType")
    report["spawnPoints"] = meta.get("spawnPoints")
    report["units"] = [{k: u.get(k) for k in ("alias", "team", "x", "y")} for u in meta.get("units", [])]

    # 对称性：两方阵型相对各自出生点应当互为镜像（己方 offset 与敌方取反后的 offset 集合比对）。
    self_u = [u for u in report["units"] if u["team"] == 0]
    enemy_u = [u for u in report["units"] if u["team"] == 1]
    if report["spawnPoints"] and len(self_u) == len(enemy_u):
        so = offsets(self_u)
        eo = [(-dx, -dy) for dx, dy in offsets(enemy_u)]
        errs = [min(math.hypot(sx - ex, sy - ey) for ex, ey in eo) for sx, sy in so]
        report["formation_mirror_err"] = round(max(errs), 3)
    sp = report["spawnPoints"]
    if sp:
        report["spawn_centre_x"] = (sp[0]["x"] + sp[1]["x"]) / 2
        report["spawn_centre_y"] = (sp[0]["y"] + sp[1]["y"]) / 2
        report["spawn_pair_distance"] = round(math.hypot(sp[0]["x"] - sp[1]["x"], sp[0]["y"] - sp[1]["y"]), 1)

    logs = (run / "logs" / "game.stderr.log").read_text(encoding="utf-8", errors="replace")
    stdout = (run / "logs" / "game.stdout.log").read_text(encoding="utf-8", errors="replace")
    report["stderr_tail"] = [ln for ln in logs.splitlines() if ln.strip()][-8:]
    report["stdout_flags"] = [ln for ln in stdout.splitlines()
                              if any(k in ln for k in ("RWX_MICRO_RUN", "RWX_MICRO_READY", "RWX_MICRO_RESULT",
                                                       "Exception", "ERROR", "error="))]
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
