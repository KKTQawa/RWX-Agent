"""Rebuild the `## CASE` block of evaluate/report.md from evaluate/output/micro.

Harness grouping mirrors `## 完整对局`. Only the bytes between `## CASE` and the
next `## ` heading are replaced; every other part of report.md is left alone.
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"X:\game\RWX")
MICRO = ROOT / "evaluate" / "output" / "micro"
REPORT = ROOT / "evaluate" / "report.md"

HEAD = ("| 指标（满分 / 上限） | 样本数（w/o / w/ IQR） | 平均数（w/o / w/ IQR） | "
        "中位数（w/o / w/ IQR） | IQR 范围（Q1–Q3） | 极大值 | 极小值 |")

# 与 `## 完整对局` 的排列顺序一致；不在表里的 harness 排在其后，参照组最后
# 标题与 `## 完整对局` 逐字一致；`meta` 里的原始拼写 → 报告的标题拼写
PROFILE_NAME = {"Pi": "Pi", "CommandCode": "Commandcode", "OpenCode v2": "Opencodev2",
                "DSH": "DSH", "Codex": "Codex"}
PROVIDER_NAME = {"OpenCode": "opencode", "opencode-go": "opencode", "command-code": "commandcode",
                 "OpenAI Official": "openai-official"}
PROFILE_ORDER = ["Pi", "Commandcode", "Opencodev2", "DSH", "Codex"]
REF_ORDER = ["人类", "脚本基线"]

CASES = ["CASE1-duel", "CASE2-LTE", "CASE3-Transport", "CASE4-Retreat"]
SHORT = {c: f"CASE{i + 1}" for i, c in enumerate(CASES)}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def q(v, p):
    o = sorted(v)
    pos = (len(o) - 1) * p
    lo = int(pos)
    hi = min(lo + 1, len(o) - 1)
    return o[lo] + (o[hi] - o[lo]) * (pos - lo)


def stat_row(head: str, nums: list[float]) -> str:
    if not nums:
        return f"| {head} | 0/0 | 未记录 | 未记录 | — | — | — |"
    q1, q3 = q(nums, .25), q(nums, .75)
    inside = [v for v in nums if q1 <= v <= q3] or nums  # N<=2 的 IQR 修剪会清空，退回全样本
    return (f"| {head} | {len(nums)}/{len(inside)} | {st.mean(nums):.3f}/{st.mean(inside):.3f} | "
            f"{st.median(nums):.3f}/{st.median(inside):.3f} | {q1:.3f}–{q3:.3f} | "
            f"{max(nums):.3f} | {min(nums):.3f} |")


def name(mapping: dict, value) -> str:
    raw = str(value or "?")
    return mapping.get(raw, raw.strip().lower().replace(" ", "-"))


def heading(meta: dict) -> str:
    """Section title, in the `工具 + 模型(provider,effort)` shape used by 完整对局."""
    if str(meta.get("mode")) == "human":
        return "人类"
    tools = meta.get("tools") or []
    models = meta.get("models") or []
    if not tools and not models:
        return "脚本基线"
    prof = name(PROFILE_NAME, (tools[0] if tools else {}).get("profile"))
    model = models[0] if models else {}
    bits = [name(PROVIDER_NAME, model.get("provider"))] if model.get("provider") else []
    if model.get("thinking"):
        bits.append(str(model["thinking"]))
    return f"{prof} + {model.get('id') or '?'}({','.join(bits)})" if bits else f"{prof} + {model.get('id') or '?'}"


def group_key(meta: dict) -> tuple[int, str]:
    title = heading(meta)
    if title in REF_ORDER:
        return (len(PROFILE_ORDER) + REF_ORDER.index(title), title)
    prof = title.split(" + ")[0]
    return (PROFILE_ORDER.index(prof) if prof in PROFILE_ORDER else len(PROFILE_ORDER) - 1, title)


def duration(items: dict, result: dict):
    detail = (items.get("duration") or {}).get("detail") or {}
    if isinstance(detail.get("durationSeconds"), (int, float)):
        return float(detail["durationSeconds"])
    if isinstance(result.get("gameMs"), (int, float)):
        return result["gameMs"] / 1000.0
    return None


def match_id(meta: dict, folder: str) -> str:
    """Stable 8-char token: meta.id, else the pre-stamp `_<token>` suffix, else a hash of the name."""
    if meta.get("id"):
        return str(meta["id"])
    tail = re.search(r"_([a-z0-9]{8})$", folder)
    return tail.group(1) if tail else hashlib.sha1(folder.encode("utf-8")).hexdigest()[:8]


def load() -> list[dict]:
    rows = []
    for case in CASES:
        for run in sorted((MICRO / case).iterdir()):
            if not run.is_dir() or not (run / "result.json").is_file():
                continue
            meta = read_json(run / "meta.json")
            result = read_json(run / "result.json")
            met = run / "eval" / "metrics.json"
            score = (read_json(met).get("score") or {}) if met.is_file() else {}
            items = {i.get("id"): i for i in score.get("items") or []}
            outcome = str(result.get("outcome") or "")
            rec = dict(
                id=match_id(meta, run.name),
                folder=run.name,
                case=case,
                task=str(meta.get("task") or "—"),
                seed=meta.get("seed"),
                group=group_key(meta),
                title=heading(meta),
                outcome=outcome,
                win=outcome in ("win", "success"),
                draw=outcome in ("draw", "timeout"),
                score=score.get("total") if isinstance(score.get("total"), (int, float)) else None,
                seconds=duration(items, result),
            )
            mech = (items.get("mech_damage") or {}).get("detail") or {}
            if mech.get("units"):
                rec.update(
                    mechs=mech["mechs"],
                    alive=mech["mechs"] - mech["destroyed"],
                    hp=[float(u["hpDamage"]) for u in mech["units"]],
                    shield=[float(u["shieldDamage"]) for u in mech["units"]],
                    max_hp=float(mech["maxHpB1"]),
                    max_shield=float(mech["maxShieldB2"]),
                )
                assert abs(sum(rec["hp"]) - mech["hpDamageA1"]) < 1e-6, f"{run.name}: hp rows vs A1"
                assert abs(sum(rec["shield"]) - mech["shieldDamageA2"]) < 1e-6, f"{run.name}: shield rows vs A2"
            rows.append(rec)
    return rows


def cell_score(r):
    return f"{r['score']:.3f}" if r["score"] is not None else "未评分"


def cell_seconds(r):
    return f"{r['seconds']:.1f} s" if r["seconds"] is not None else "未记录"


def g(v):
    return f"{v:g}"


def cell_loss(r):
    if not r.get("mechs"):
        return "—"
    hp, sh = r["hp"], r["shield"]
    return (f"存活:{r['alive']}/{r['mechs']} 承受伤害 "
            f"{'+'.join(g(v) for v in hp)}={g(sum(hp))}/{g(r['max_hp'])}(血量) "
            f"{'+'.join(g(v) for v in sh)}={g(sum(sh))}/{g(r['max_shield'])}(护盾)")


def case_sort(r):
    """Within a harness: CASE order first, then best-first inside each CASE."""
    idx = CASES.index(r["case"])
    if r["case"] == "CASE1-duel":
        return (idx, not r["win"], -(r["score"] or 0), r["id"])
    return (idx, not r["win"], r["seconds"] if r["seconds"] is not None else 1e9,
            -(r["score"] or 0), r["id"])


def metric_rows(rows: list[dict]) -> list[str]:
    """Only the metrics this CASE is scored on; a CASE with no runs contributes no row."""
    out = []
    for case in CASES:
        sub = [r for r in rows if r["case"] == case]
        if not sub:
            continue
        tag = SHORT[case]
        if case == "CASE1-duel":
            out.append(stat_row(f"{tag} 分数 / 100 ↑", [r["score"] for r in sub if r["score"] is not None]))
            mech = [r for r in sub if r.get("mechs")]
            out.append(stat_row(f"{tag} 存活率（a/b） ↑", [r["alive"] / r["mechs"] for r in mech]))
            out.append(stat_row(f"{tag} 血量损失率（x4/X4） ↓", [sum(r["hp"]) / r["max_hp"] for r in mech]))
            out.append(stat_row(f"{tag} 护盾损失率（y4/Y4） ↓", [sum(r["shield"]) / r["max_shield"] for r in mech]))
        elif case == "CASE4-Retreat":
            out.append(stat_row(f"{tag} 分数 / 100 ↑", [r["score"] for r in sub if r["score"] is not None]))
            out.append(stat_row(f"{tag} 完成目标用时（秒） —",
                                [r["seconds"] for r in sub if r["seconds"] is not None]))
        else:                                   # CASE2/CASE3 只关注完成用时
            out.append(stat_row(f"{tag} 完成目标用时（秒） —",
                                [r["seconds"] for r in sub if r["seconds"] is not None]))
    return out


def detail_cells(r: dict) -> tuple[str, str, str, str]:
    """胜负 / 分数 / 完成用时 / 部队损失 — `-` where the CASE does not score that metric."""
    mark, score, secs, loss = "-", "-", "-", "-"
    if r["case"] in ("CASE2-LTE", "CASE3-Transport"):
        secs = cell_seconds(r)
    else:
        mark = "胜" if r["win"] else ("平" if r["draw"] else "负")
        score = cell_score(r)
        if r["case"] == "CASE1-duel":
            loss = cell_loss(r)
        else:
            secs = cell_seconds(r)
    return mark, score, secs, loss


def section(title: str, rows: list[dict]) -> list[str]:
    rows = sorted(rows, key=case_sort)
    out = [f"### {title}"]
    for case in ("CASE1-duel", "CASE4-Retreat"):     # 只有这两个 CASE 有胜负
        sub = [r for r in rows if r["case"] == case]
        if not sub:
            continue
        wins = sum(1 for r in sub if r["win"])
        draws = sum(1 for r in sub if r["draw"])
        out += ["", f"{SHORT[case]}胜率：{wins}/{draws}/{len(sub) - wins - draws}"]
    out += ["", "#### 总表", "", HEAD, "|---|---|---|---|---|---|---|"]
    out += metric_rows(rows)
    out += ["", "#### 逐局明细-越靠前越优秀", "",
            "| 对局 id | CASE | 任务 | 对局目录 | 胜负 | 分数 /100 | 完成用时 | 部队损失 |",
            "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        task = f"{r['task']} (s{r['seed']})" if r["seed"] is not None else r["task"]
        mark, score, secs, loss = detail_cells(r)
        out.append(f"| `{r['id']}` | {SHORT[r['case']]} | {task} | {r['folder']} | {mark} | "
                   f"{score} | {secs} | {loss} |")
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rows = load()
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault(r["group"], []).append(r)

    body = ["## CASE", ""]
    for key in sorted(groups):
        body += section(key[1], groups[key]) + [""]
        print(f"{key[1]}: {len(groups[key])}")

    lines = REPORT.read_text(encoding="utf-8").splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip() == "## CASE"), None)
    if start is None:
        raise SystemExit("report.md has no `## CASE` heading")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    new = lines[:start] + body + lines[end:]
    REPORT.write_text("\n".join(new).rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    print(f"replaced lines {start + 1}–{end} with {len(body)} lines")


if __name__ == "__main__":
    main()
