#!/usr/bin/env python3
"""Point a CASE prompt at its run directory, touching only the path on line 7.

    python evaluate/tools/set_prompt_run.py --case CASE1-duel --id micro-case1-pi1

The four prompts wrap that path differently (space after the colon, backticks), so the
surrounding text is preserved verbatim and only the directory is swapped.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(r"X:\game\RWX")
MICRO = ROOT / "evaluate" / "micro"
RUN_ROOT = Path(r"X:\game\RWX-multiagent")
LINE = re.compile(r"(?<=[`: ])(X:\\game\\RWX-multiagent\\)([A-Za-z0-9._-]+)")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True, help="CASE1-duel / CASE2-LTE / CASE3-Transport / CASE4-Retreat")
    ap.add_argument("--id", required=True, help="run directory name, e.g. micro-case1-pi1")
    ap.add_argument("--apply", action="store_true", help="write; without it only print the change")
    args = ap.parse_args()

    if not args.id.startswith("micro-"):
        raise SystemExit(f"--id must start with 'micro-': {args.id!r}")
    if not (MICRO / args.case).is_dir():
        raise SystemExit(f"unknown case: {args.case}")

    prompt = MICRO / args.case / "prompt_single.md"
    lines = prompt.read_text(encoding="utf-8").splitlines(keepends=True)
    hits = [i for i, l in enumerate(lines) if str(RUN_ROOT) in l]
    if len(hits) != 1:
        raise SystemExit(f"expected exactly one run-path line in {prompt}, found {len(hits)}")
    i = hits[0]
    old, new = lines[i], LINE.sub(lambda m: m.group(1) + args.id, lines[i])
    if old == new:
        raise SystemExit(f"line {i + 1} has no X:\\game\\RWX-multiagent\\<dir> to replace")
    print(f"line {i + 1}:\n  - {old.rstrip()}\n  + {new.rstrip()}")
    if not (RUN_ROOT / args.id).exists():
        print(f"warning: {RUN_ROOT / args.id} does not exist yet")
    if args.apply:
        lines[i] = new
        prompt.write_text("".join(lines), encoding="utf-8", newline="\n")
        print("written", prompt)


if __name__ == "__main__":
    main()
