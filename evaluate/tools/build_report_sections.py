"""Surgically refresh evaluate/report.md section data.

Only the 胜负 line, the 8 metric rows and the per-match detail rows are rewritten;
headings, table headers, separators and any hand edit elsewhere are preserved.
"""
import json
import re
import statistics as st
from collections import Counter
from pathlib import Path

ROOT = Path(r"X:\game\RWX")
OUT = ROOT / "evaluate" / "output"
REPORT = ROOT / "evaluate" / "report.md"

RANK = [("f2", "资金 v2 扣分", False), ("f3", "资金 v3 扣分", False),
        ("flu", "流畅度 得分", True), ("s1", "Stage1 v2 得分", True)]
EXTRA = [("win", "时长 · 评分窗口（秒）", None), ("game", "时长 · 游戏（秒）", None),
         ("total", "总分 v2.1 得分", True), ("s3v3", "Stage3 v2.1 得分", True)]
COLUMNS = RANK + EXTRA

SECTIONS = {
    "### Pi + DeepSeek V4.1 Flash(opencode,high)":
        lambda m, r: prof(m) in ("pi", "Pi") and prov(m).lower().startswith("opencode"),
    "### Pi + DeepSeek V4.1 Flash-latest(commandcode,high)":
        lambda m, r: prof(m) in ("pi", "Pi") and prov(m) == "command-code",
    "### Commandcode + DeepSeek V4.1 Flash-latest(commandcode,high)":
        lambda m, r: prof(m) == "CommandCode" and prov(m) == "command-code",
    "### Opencodev2 + DeepSeek V4.1 Flash-latest(commandcode,high)":
        lambda m, r: prof(m) == "OpenCode v2" and prov(m) == "command-code",
    "### DSH + DeepSeek V4.1 Flash-latest(commandcode,high)":
        lambda m, r: prof(m) in ("DSH", "DSH + RWX CLI") and prov(m) == "command-code",
    "### 人类": lambda m, r: prof(m) == "Human",
    "### NPC": lambda m, r: prof(m) == "NPC",
}


def prof(m):
    return str((m.get("tools") or {}).get("profile") or "")


def prov(m):
    return "|".join(sorted({str(x.get("provider")) for x in (m.get("models") or [])})) or "-"


def _replay_cfg(meta):
    """Same 我方 vs 敌方 wording as fix_report_detail.py, read from the replay."""
    global _CFG_MOD
    try:
        if _CFG_MOD is None:
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "fix_report_detail", Path(__file__).with_name("fix_report_detail.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _CFG_MOD = mod
        return _CFG_MOD.config(meta) if meta.get("_dir") else None
    except Exception:
        return None


_CFG_MOD = None


def config(meta):
    label = _replay_cfg(meta)
    if label:
        return label
    teams = [str(t) for t in ((meta.get("map") or {}).get("teams") or [])]
    fmt = next((t.strip() for t in teams if re.fullmatch(r"\d+v\d+", t.strip())), None)
    players, ais = 0, []
    for t in teams:
        m = re.search(r"(?:^|\=)\s*(Player|AI\s*-\s*[A-Za-z0-9._-]+)", t)
        if m:
            if m.group(1) == "Player":
                players += 1
            else:
                ais.append(re.sub(r"AI\s*-\s*", "", m.group(1)).strip())
    if fmt:
        return f"{fmt} vs {('AI ' + '/'.join(ais)) if ais else 'AI'}"
    if players and len(ais) == 1:
        return f"1v1 AI {ais[0]}"
    if len(ais) == 2 and not players:
        return f"AI {ais[0]} vs AI {ais[1]}"
    if ais:
        return " + ".join(f"AI {a}" for a in ais) + (f" vs {players} player" if players else "")
    return "—"


def q(v, p):
    o = sorted(v)
    pos = (len(o) - 1) * p
    lo = int(pos)
    hi = min(lo + 1, len(o) - 1)
    return o[lo] + (o[hi] - o[lo]) * (pos - lo)


def ranks(v, higher):
    order = sorted(range(len(v)), key=lambda i: v[i], reverse=higher)
    out = [0.0] * len(v)
    s = 0
    while s < len(order):
        e = s
        while e + 1 < len(order) and v[order[e + 1]] == v[order[s]]:
            e += 1
        avg = (s + 1 + e + 1) / 2
        for p in range(s, e + 1):
            out[order[p]] = avg
        s = e + 1
    return out


def load():
    summary = json.loads((OUT / "_v2-summary.json").read_text(encoding="utf-8"))
    rows21 = {r["relativePath"]: r for r in
              json.loads((OUT / "_v21-summary.json").read_text(encoding="utf-8"))["rows"]}
    out = []
    for e in summary["evaluated"]:
        if e["archive"] != "current":
            continue
        folder = e["relativePath"]
        d = OUT / folder
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        meta["_dir"] = folder
        r21 = rows21.get(folder, {})
        stage3 = json.loads((d / "stage_3" / "score.json").read_text(encoding="utf-8"))
        extra = json.loads((d / "extra" / "score.json").read_text(encoding="utf-8"))
        out.append(dict(
            id=meta.get("id") or meta.get("matchId") or folder[-8:], folder=folder,
            map=(meta.get("map") or {}).get("name") or folder,
            outcome=(meta.get("result") or {}).get("label") or "未记录",
            cfg=config(meta),
            date=str(((meta.get("timing") or {}).get("startedAt") or "")[:10]),
            f2=next((i.get("deduction") for i in stage3.get("breakdown", [])
                     if i.get("family") == "STAGE3_FUNDS"), None),
            f3=r21.get("fundsV3"), flu=extra.get("fluency"),
            s1=e.get("scores", {}).get("stage1v2"),
            win=r21.get("windowSeconds"), game=(meta.get("timing") or {}).get("gameSeconds"),
            total=r21.get("totalV21"), s3v3=r21.get("stage3V3"), meta=meta))
    return out


def metric_rows(rows):
    out = {}
    for key, label, _ in COLUMNS:
        nums = [r[key] for r in rows if isinstance(r[key], (int, float))]
        if not nums:
            out[label] = f"| {label} | 0/0 | 未记录 | 未记录 | — | — | — |"
            continue
        q1, q3 = q(nums, .25), q(nums, .75)
        inside = [v for v in nums if q1 <= v <= q3]
        arrow = "↓" if key in ("f2", "f3") else ("↑" if key != "win" and key != "game" else "—")
        head = (f"{label} —" if key in ("win", "game")
                else f"{label} / {30 if key in ('f2','f3') else 100} {arrow}")
        out[label] = (f"| {head} | {len(nums)}/{len(inside)} | {st.mean(nums):.3f}/{st.mean(inside):.3f} | "
                      f"{st.median(nums):.3f}/{st.median(inside):.3f} | {q1:.3f}–{q3:.3f} | "
                      f"{max(nums):.3f} | {min(nums):.3f} |")
    return out


def detail_rows(rows):
    scored = [r for r in rows if isinstance(r["flu"], (int, float)) and isinstance(r["total"], (int, float))]
    for i, r in enumerate(scored):
        r["rank_sum"] = sum(ranks([x[k] for x in scored], hi)[i] for k, _, hi in RANK)
    scored.sort(key=lambda r: (r["rank_sum"], -r["flu"], -r["total"], r["id"]))
    one = {"胜利": "胜", "战败": "负", "平局": "平"}
    out = []
    for r in scored:
        win = f"{r['win']:.0f} s" if isinstance(r["win"], (int, float)) else "未记录"
        game = f"{r['game']:.1f}" if isinstance(r["game"], (int, float)) else "未记录"
        out.append(f"| `{r['id']}` | {one.get(r['outcome'], r['outcome'])} | {r['folder']} | {r['map']} | "
                   f"{r['cfg']} | {r['f2']:.3f} | {r['f3']:.3f} | {r['flu']:.3f} | {r['s1']:.3f} | "
                   f"{win} | {game} |")
    return out


def refresh(span, rows):
    metric = metric_rows(rows)
    wins = Counter(r["outcome"] for r in rows)
    summary_line = (f"胜负：{wins.get('胜利', 0)} 胜 / {wins.get('战败', 0)} 负 / "
                    f"{wins.get('平局', 0)} 平")
    detail = detail_rows(rows)
    out, in_detail, inserted = [], False, False
    for line in span:
        if line.startswith("#### 逐局明细"):
            in_detail = True
            out.append(line)
            continue
        if line.startswith("胜负："):
            out.append(summary_line)
            continue
        if not in_detail:
            hit = next((k for k in metric if line.startswith(f"| {k}")), None)
            out.append(metric[hit] if hit else line)
            continue
        if line.startswith("| `"):          # old data row → drop
            continue
        out.append(line)
        if not inserted and line.startswith("|---") and "对局 id" not in line:
            pass
    # insert new data rows right under the detail separator; everything after it
    # in a section is old data rows plus a trailing blank line, so cut there
    hdr = next((i for i, l in enumerate(out) if l.startswith("| 对局 id")), None)
    if hdr is not None and hdr + 1 < len(out) and out[hdr + 1].startswith("|---"):
        out = out[:hdr + 2] + detail
    else:
        sep = next((i for i, l in enumerate(out) if l.startswith("|---")), None)
        if sep is not None:
            out[sep + 1:sep + 1] = detail
        else:
            out += detail
    return out


def main():
    rows = load()
    groups = {h: [r for r in rows if p(r["meta"], r)] for h, p in SECTIONS.items()}
    for h, g in groups.items():
        print(f"{h}: {len(g)}")

    lines = REPORT.read_text(encoding="utf-8").splitlines()
    # only the `## 完整对局` block is ours; `## CASE` and anything after it is not
    lo = next((i for i, l in enumerate(lines) if l.strip() == "## 完整对局"), 0)
    hi = next((i for i in range(lo + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    heads = [i for i in range(lo, hi) if lines[i].startswith("### ")] + [hi]
    out = list(lines)
    for idx in range(len(heads) - 2, -1, -1):
        start, end = heads[idx], heads[idx + 1]
        heading = out[start]
        key = heading if heading in SECTIONS else ("### NPC" if heading.startswith("### NPC") else None)
        if not key or not groups.get(key):
            continue
        new_head = "### NPC(AI - Hard-up)" if key == "### NPC" else heading
        span, trail = out[start + 1:end], []
        while span and not span[-1].strip():
            trail.insert(0, span.pop())
        out[start:end] = [new_head] + refresh(span, groups[key]) + trail
    REPORT.write_text("\n".join(out).rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    print("wrote", REPORT)


if __name__ == "__main__":
    main()
