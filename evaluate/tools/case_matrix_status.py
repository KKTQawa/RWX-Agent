#!/usr/bin/env python3
"""Coverage matrix for the micro CASE archive: harness × CASE → number of scored runs.

    python evaluate/tools/case_matrix_status.py            # current matrix + gap to 3
    python evaluate/tools/case_matrix_status.py --target 3
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location("bc", _TOOLS / "build_case_sections.py")
bc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(bc)

SHORT = {"CASE1-duel": "CASE1", "CASE2-LTE": "CASE2",
         "CASE3-Transport": "CASE3", "CASE4-Retreat": "CASE4"}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=3)
    args = ap.parse_args()

    rows = bc.load()
    titles = sorted({r["group"] for r in rows})
    counts: dict[tuple, int] = {}
    scored: dict[tuple, int] = {}
    for r in rows:
        key = (r["title"], r["case"])
        counts[key] = counts.get(key, 0) + 1
        scored[key] = scored.get(key, 0) + (1 if r["score"] is not None else 0)

    width = max(len(t) for _, t in titles) + 2
    print("harness".ljust(width) + "".join(f"{SHORT[c]:>8}" for c in bc.CASES)
          + f"{'合计':>8}{'缺口':>8}")
    gaps = 0
    for _, title in titles:
        cells, total, gap = [], 0, 0
        for c in bc.CASES:
            n = counts.get((title, c), 0)
            total += n
            need = max(0, args.target - n)
            gap += need
            cells.append(f"{n}" if n >= args.target else f"{n}（缺{need}）")
        gaps += gap
        print(title.ljust(width) + "".join(f"{c:>8}" for c in cells) + f"{total:>8}{gap:>8}")
    print(f"\n目标 {args.target} 局/格；总缺口 {gaps} 局；已归档 {len(rows)} 局"
          f"（含未评分 {sum(1 for r in rows if r['score'] is None)} 局）")


if __name__ == "__main__":
    main()
