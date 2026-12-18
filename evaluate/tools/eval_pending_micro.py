#!/usr/bin/env python3
"""Score every archived micro run that has no eval/metrics.json yet.

    python evaluate/tools/eval_pending_micro.py [--apply]

A run is "pending" when its meta.json exists but eval/metrics.json does not; those runs
are invisible to the coverage matrix's scoring filters even though their evidence is fine.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"X:\game\RWX")
ARCHIVE = ROOT / "evaluate" / "output" / "micro"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    pending = []
    for case_dir in sorted(ARCHIVE.iterdir()):
        if not case_dir.is_dir() or not case_dir.name.startswith("CASE"):
            continue
        for run in sorted(case_dir.iterdir()):
            if not run.is_dir() or not (run / "meta.json").is_file():
                continue
            if (run / "eval" / "metrics.json").is_file():
                continue
            if not (run / "result.json").is_file():
                continue
            pending.append((case_dir.name, run))

    print(f"{len(pending)} runs without eval/metrics.json")
    for case, run in pending:
        print(f"  {case} :: {run.name[:60]}")
    if not args.apply or not pending:
        return

    for case, run in pending:
        cmd = [sys.executable, "-B", str(ROOT / "evaluate" / "micro" / case / "evaluate.py"), str(run)]
        if case == "CASE1-duel":
            cmd += ["--dist", str(ROOT / "desktop" / "build" / "headless")]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=ENV, cwd=str(ROOT), timeout=1200)
        ok = (run / "eval" / "metrics.json").is_file()
        score = "?"
        for line in (p.stdout or "").splitlines():
            if '"score"' in line and "total" in line:
                try:
                    score = json.loads(line)["score"]["total"]
                    break
                except Exception:
                    pass
            if "score=" in line:
                score = line.split("score=")[-1].split()[0]
                break
        print(f"  {'OK ' if ok else 'FAIL'} {score:>6} {run.name[:56]}")
        if not ok:
            print(f"       {(p.stderr or '').strip().splitlines()[-1][:140] if p.stderr else ''}")


if __name__ == "__main__":
    main()
