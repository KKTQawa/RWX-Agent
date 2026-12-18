#!/usr/bin/env python3
"""Run the CASE matrix unattended: one lane per case, N runs in parallel.

Each slot does the full manager loop: start the managed run, point the prompt at it,
drive the harness headlessly, then collect → stamp → evaluate. Lanes are keyed by
case because the four `prompt_single.md` files are shared per case.

    python evaluate/tools/run_case_batch.py --harness pic --lanes case2,case3
    python evaluate/tools/run_case_batch.py --harness cc --dry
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
MICRO = ROOT / "evaluate" / "micro"
ARCHIVE = ROOT / "evaluate" / "output" / "micro"
RUNS = Path(r"X:\game\RWX-multiagent")
NODE = r"C:\nvm4w\nodejs\node.exe"
PI = r"A:\nodejs\node_modules\@earendil-works\pi-coding-agent\dist\bundle\cli.js"
CMDCODE = r"A:\nodejs\node_modules\command-code\dist\index.mjs"
OPENCODE = r"A:\nodejs\node_modules\@opencode\cli\bin\opencode.exe"
DSH = r"A:\nodejs\dsh.cmd"
DSH_OVERLAY = str(ROOT / "evaluate" / "tools" / "dsh-case-overlay.yml")

CASES = {
    "case1": ("CASE1-duel", "task=1_2_2,seed=1331,track=realtime"),
    "case2": ("CASE2-LTE", "task=2_7_4,seed=1331,track=realtime"),
    "case3": ("CASE3-Transport", "task=3_3_1,seed=1331,track=realtime"),
    "case4": ("CASE4-Retreat", "task=4_2_1,seed=1331,track=realtime"),
}

# stdin=True → prompt on stdin, else the prompt is appended as one argv item
HARNESS = {
    "pi": dict(cmd=[NODE, PI, "--provider", "opencode-go", "--model", "deepseek-v4.1-flash",
                    "--thinking", "high", "--print"], stdin=True, timeout=2400,
               stamp=("opencode-go", "DeepSeek V4.1 Flash", "high", "Pi")),
    "pic": dict(cmd=[NODE, PI, "--provider", "command-code", "--model", "deepseek/deepseek-v4.1-flash",
                     "--thinking", "high", "--print"], stdin=True, timeout=2400,
                stamp=("command-code", "DeepSeek V4.1 Flash-latest", "high", "Pi")),
    "cc": dict(cmd=[NODE, CMDCODE, "-p", "--model", "deepseek/deepseek-v4.1-flash", "--effort", "high",
                    "--yolo", "--max-turns", "200"], stdin=True, timeout=2400,
               stamp=("command-code", "DeepSeek V4.1 Flash-latest", "high", "CommandCode")),
    "oc": dict(cmd=[OPENCODE, "run", "--auto", "--model",
                    "commandcode/deepseek/deepseek-v4.1-flash#high"], stdin=False, timeout=2400,
               stamp=("command-code", "DeepSeek V4.1 Flash-latest", "high", "OpenCode v2")),
    # DSH runs the same participant as the instance on :3031: commandcode/deepseek-v4.1-flash, high.
    # `--patch` is a launcher flag: it must sit between the profile name and the app args.
    "dsh": dict(cmd=[DSH, "--profile", "headless", "--patch", DSH_OVERLAY,
                     "--permission-mode", "danger-full-access", "--approval-policy", "never", "-"],
                stdin=True, timeout=2400,
                stamp=("command-code", "DeepSeek V4.1 Flash-latest", "high", "DSH")),
}

RUN_PATH = re.compile(r"(X:\\game\\RWX-multiagent\\)([A-Za-z0-9._-]+)")
LOCK = threading.Lock()


def log(msg: str) -> None:
    with LOCK:
        print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=ENV, **kw)


def cli(run: Path, *args, timeout=60):
    return sh(["cmd", "/c", str(run / "rwx.cmd"), *args], timeout=timeout)


def archived(harness: str, case: str) -> int:
    """How many runs of this harness are already in the archive for this case."""
    tool = HARNESS[harness]["stamp"][3]
    want_prov, want_model = HARNESS[harness]["stamp"][0], HARNESS[harness]["stamp"][1]
    n = 0
    for d in (ARCHIVE / CASES[case][0]).iterdir():
        meta = d / "meta.json"
        if not meta.is_file():
            continue
        m = json.loads(meta.read_text(encoding="utf-8-sig"))
        tools = m.get("tools") or []
        models = m.get("models") or []
        if not tools or not models:
            continue
        if str(tools[0].get("profile")) != tool:
            continue
        if str(models[0].get("provider")).lower() not in want_prov.lower() and \
                not str(models[0].get("provider")).lower().startswith(want_prov.lower()[:6]):
            continue
        if str(models[0].get("id")) != want_model:
            continue
        metrics = d / "eval" / "metrics.json"
        if not metrics.is_file():
            continue
        if (json.loads(metrics.read_text(encoding="utf-8-sig")).get("score") or {}).get("status") == "REJECTED":
            continue          # timeout/invalid runs do not count toward the 3
        n += 1
    return n


def wait_lobby(run: Path, seconds=180) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if (run / "port").is_file():
            r = cli(run, "rwx-micro-lobby-status", timeout=30)
            if "phase=lobby" in (r.stdout or ""):
                return True
        time.sleep(4)
    return False


def run_slot(harness: str, case: str, attempt: int, dry: bool) -> str:
    spec = HARNESS[harness]
    case_dir, case_args = CASES[case]
    # Never reuse a directory: bump past any leftover from an earlier attempt.
    while (RUNS / f"micro-{case}-{harness}{attempt}").exists():
        attempt += 1
    name = f"micro-{case}-{harness}{attempt}"
    run = RUNS / name
    tag = f"{case}/{harness}#{attempt}"

    log(f"{tag} launching {name}")
    launcher = subprocess.Popen(
        ["pwsh", "-NoProfile", "-Command",
         f"Set-Location X:\\game\\RWX; .\\agent-operation\\server\\start-micro-evaluation-run.ps1 "
         f"-Run {run} -Case {case_dir} -CaseArgs '{case_args}'"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not wait_lobby(run):
        launcher.kill()
        return f"{tag} FAIL: never reached lobby"
    log(f"{tag} lobby ready")

    # One prompt per run: lanes may share a case without rewriting each other's file.
    prompt = RUN_PATH.sub(lambda m: m.group(1) + name,
                          (MICRO / case_dir / "prompt_single.md").read_text(encoding="utf-8"), count=1)
    if name not in prompt:
        launcher.kill()
        return f"{tag} FAIL: prompt line 7 not rewritten"
    (RUNS / f"{name}.prompt.md").write_text(prompt, encoding="utf-8", newline="\n")

    cmd = [c for c in spec["cmd"]]
    stdin_text = prompt
    if not spec["stdin"]:
        cmd.append(prompt)
        stdin_text = None
    log(f"{tag} agent start")
    started = time.time()
    try:
        agent = subprocess.run(cmd, cwd=str(ROOT), input=stdin_text, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=spec["timeout"])
        out = (agent.stdout or "") + "\n" + (agent.stderr or "")
    except subprocess.TimeoutExpired:
        out = "agent timed out"
    log(f"{tag} agent done in {time.time() - started:.0f}s")

    bundle = next(iter((run / "micro-output").glob("*/")), None) if (run / "micro-output").is_dir() else None
    if bundle is None or not (bundle / "result.json").is_file():
        # the launcher may still be flushing; give it a moment
        for _ in range(20):
            time.sleep(5)
            bundle = next(iter((run / "micro-output").glob("*/")), None) if (run / "micro-output").is_dir() else None
            if bundle and (bundle / "result.json").is_file():
                break
        else:
            launcher.kill()
            (RUNS / f"{name}_agent.log").write_text(out, encoding="utf-8")
            return f"{tag} FAIL: no result.json"
    launcher.wait(timeout=600)

    result = json.loads((bundle / "result.json").read_text(encoding="utf-8"))
    c = sh([sys.executable, "-B", str(MICRO / "collect_runs.py"), "--run", str(run), "--apply"])
    moved = [l for l in (c.stdout or "").splitlines() if "MOVE" in l]
    if not moved:
        return f"{tag} FAIL: collect refused ({c.stderr.strip()[:120]})"
    dest = Path(moved[-1].split("->")[-1].strip())
    prov, model, thinking, tool = spec["stamp"]
    s = sh([sys.executable, "-B", str(ROOT / "evaluate" / "tools" / "stamp_micro_meta.py"),
            "--run", str(dest), "--provider", prov, "--model", model, "--thinking", thinking,
            "--tool", tool, "--runner", "agent", "--attempt", str(attempt), "--apply"])
    stamped = Path((dest.parent / dest.name))  # stamp renames the directory
    renamed = [l.split("->")[-1].strip() for l in (s.stdout or "").splitlines() if "dir:" in l]
    if renamed:
        stamped = dest.parent / renamed[-1]
    (RUNS / f"{name}_agent.log").write_text(out, encoding="utf-8")

    ev = [sys.executable, "-B", str(MICRO / case_dir / "evaluate.py"), str(stamped)]
    if case == "case1":
        ev += ["--dist", "desktop/build/headless"]
    e = sh(ev, timeout=900)
    score = "?"
    for line in (e.stdout or "").splitlines():
        if '"score"' in line and "total" in line:
            try:
                score = json.loads(line)["score"]["total"]
                break
            except Exception:
                pass
        m = re.search(r"score=([\d.]+)", line)
        if m:
            score = float(m.group(1))
            break
    return (f"{tag} OK {result['outcome']} {result['gameMs'] / 1000:.1f}s score={score}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--harness", action="append", required=True,
                    help="pi / pic / cc / oc / dsh (repeatable)")
    ap.add_argument("--lanes", default="case1,case2,case3,case4")
    ap.add_argument("--target", type=int, default=3)
    ap.add_argument("--parallel", type=int, default=4, help="how many runs at once")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    lanes = [c for c in args.lanes.split(",") if c]
    jobs = {}
    for h in args.harness:
        for c in lanes:
            have = archived(h, c)
            missing = max(0, args.target - have)
            if missing:
                jobs.setdefault(c, []).append((h, have, missing))
    total = sum(n for v in jobs.values() for _, _, n in v)
    log(f"plan: {total} runs across {len(jobs)} lanes")
    for c, items in jobs.items():
        log(f"  {c}: " + ", ".join(f"{h}+{n} (have {k})" for h, k, n in items))
    if args.dry or not total:
        return

    slots = [(h, c, have + i + 1) for c, items in jobs.items()
             for h, have, missing in items for i in range(missing)]
    # A case can now run several harnesses at once; keep at most one game per case only
    # when the caller asks for it, otherwise fill all workers.
    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        for line in pool.map(lambda a: run_slot(a[0], a[1], a[2], args.dry), slots):
            print(" ", line, flush=True)


if __name__ == "__main__":
    main()
