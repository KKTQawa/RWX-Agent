"""把「各 harness 打过的地图」矩阵追加到 evaluate/report.md 末尾。

表头用完整四元组（工具 · 模型（提供方 · 推理档）），保证每个 harness 唯一可识别。
可重复运行：已有 `## 对局地图统计` 段会被整段替换。
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("bv", HERE / "build_report_visuals.py")
bv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bv)

REPORT = bv.br.ROOT / "evaluate" / "report.md"
TITLE = "## 对局地图统计"


def header(g):
    label, sub = g["label"], g["sub"]
    return f"{label}（{sub}）" if sub else label


def build_table(groups):
    names = [header(g) for g in groups]
    maps = sorted({r["map"] for g in groups for r in g["rows"]})
    out = ["| 地图 | " + " | ".join(names) + " |",
           "|---|" + "---|" * len(names)]
    for m in maps:
        cells = [str(sum(1 for r in g["rows"] if r["map"] == m) or "·") for g in groups]
        out.append(f"| {m} | " + " | ".join(cells) + " |")
    out.append("| **地图种类** | " + " | ".join(str(len({r["map"] for r in g["rows"]})) for g in groups) + " |")
    out.append("| **对局数** | " + " | ".join(str(len(g["rows"])) for g in groups) + " |")
    return out


def main():
    groups = bv.group_rows(bv.br.load())
    block = [TITLE, ""] + build_table(groups) + [""]
    lines = REPORT.read_text(encoding="utf-8").splitlines()
    if TITLE in lines:
        lines = lines[:lines.index(TITLE)]
        while lines and not lines[-1].strip():
            lines.pop()
    text = "\n".join(lines + block)
    REPORT.write_text(text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    print(f"appended {TITLE}: {len(groups)} harnesses, {len({r['map'] for g in groups for r in g['rows']})} maps")


if __name__ == "__main__":
    sys.exit(main())
