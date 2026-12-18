"""Surgically update only the detail-table cells of evaluate/report.md.

Rewrites column 2 (胜负 -> 单字) and column 5 (对局配置) in place; every other
cell, header line and the 总表 stay byte-identical, so hand edits survive.
"""
import json
import os
import re
from pathlib import Path

ROOT = Path(r"X:\game\RWX")
OUT = ROOT / "evaluate" / "output"
REPORT = ROOT / "evaluate" / "report.md"

ONE = {"胜利": "胜", "战败": "负", "平局": "平"}


def replay_teams(folder):
    """Authoritative team list from the replay summary: [(name, colour)]."""
    files = sorted(OUT.glob(folder + r"/replay/*.summary.txt"))
    for f in files:
        txt = f.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"队伍\s*:\n(.*?)\n\s*帧/", txt, re.S)
        if not m:
            continue
        rows = []
        for line in m.group(1).splitlines():
            mm = re.match(r"\s*t\d+\s+(.+?)\s+color=(\d+)", line)
            if mm:
                rows.append((mm.group(1).strip(), int(mm.group(2))))
        if rows:
            return rows
    return []


def side(names):
    """Compact 'ours vs theirs' side: 2x AI Hard, 1+AI Hard, AI Medium ..."""
    if all(n == names[0] for n in names):
        return f"{len(names)}x {names[0]}" if len(names) > 1 else names[0]
    return "+".join(names)


def config_from_replay(rows):
    teams = {}
    for name, colour in rows:
        teams.setdefault(colour, []).append(name.replace("AI - ", "AI "))
    if not teams:
        return None
    mine = next((c for c, ns in teams.items() if "Player" in ns), None)
    if mine is not None:
        ours = "+".join("1" if n == "Player" else n for n in teams[mine])
        rest = [side(ns) for c, ns in sorted(teams.items()) if c != mine]
        return f"{ours} vs {' + '.join(rest)}"
    return " vs ".join(side(ns) for _, ns in sorted(teams.items()))


def config(meta):
    rows = replay_teams(meta["_dir"]) if meta.get("_dir") else []
    label = config_from_replay(rows)
    if label:
        return label
    teams = [str(t) for t in ((meta.get("map") or {}).get("teams") or [])]
    mode, ais, players, other = None, [], 0, []
    for t in teams:
        m = re.fullmatch(r"\d+v\d+", t.strip())
        if m:
            mode = t.strip()
            continue
        m = re.search(r"(?:^|\=)\s*(Player|AI\s*-\s*[A-Za-z0-9._-]+)", t)
        if m:
            if m.group(1) == "Player":
                players += 1
            else:
                ais.append(re.sub(r"AI\s*-\s*", "", m.group(1)).strip())
        else:
            other.append(t.strip())
    if mode and len(ais) == 1:
        return f"{mode} AI {ais[0]}"
    if players and len(ais) == 1 and not other:
        return f"1v1 AI {ais[0]}"
    if len(ais) == 2 and not other:
        return f"AI {ais[0]} vs AI {ais[1]}"
    if ais:
        return f"AI {'+'.join(ais)}" + (f" · {'/'.join(other)}" if other else "")
    return " / ".join(teams) or "—"


def meta_index():
    idx = {}
    for mp in OUT.glob("*/meta.json"):
        try:
            m = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        m["_dir"] = mp.parent.name
        idx[mp.parent.name] = m
    return idx


def main():
    idx = meta_index()
    lines = REPORT.read_text(encoding="utf-8").splitlines()
    out, in_detail, changed_cfg, changed_out = [], False, 0, 0
    for line in lines:
        if line.startswith("#### "):
            in_detail = line.startswith("#### 逐局明细")
            out.append(line)
            continue
        if not in_detail or not line.startswith("| `"):
            out.append(line)
            continue
        cells = line.split("|")
        if len(cells) < 8:
            out.append(line)
            continue
        folder = re.search(r"\| ([^|]+?) \| (?=`|[^|]+ \|)", line)
        parts = [c.strip() for c in cells[1:-1]] if cells[-1].strip() == "" else [c.strip() for c in cells[1:]]
        try:
            folder = parts[2]
        except IndexError:
            out.append(line)
            continue
        meta = idx.get(folder)
        if not meta:
            out.append(line)
            continue
        new_out = ONE.get(parts[1], parts[1])
        new_cfg = config(meta)
        if new_out != parts[1]:
            changed_out += 1
        if new_cfg != parts[4]:
            changed_cfg += 1
            if os.environ.get("REPORT_DRY"):
                print(f"  [{parts[1]}] {folder[:48]:48} {parts[4]!r} -> {new_cfg!r}")
        parts[1] = new_out
        parts[4] = new_cfg
        out.append("| " + " | ".join(parts) + " |")
    if os.environ.get("REPORT_DRY"):
        print("dry run: no file written")
        return
    REPORT.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"detail rows updated: outcome={changed_out}, config={changed_cfg}")


if __name__ == "__main__":
    main()
