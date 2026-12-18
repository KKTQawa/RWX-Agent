"""Fixed-seat batch evaluation over a caller-supplied map panel.

Every pool entry declares its own seating (`teams`, spawn ascending, role
``candidate``/``opponent``) and how many games to play on that map (`games`).  All
opponents are built-in Very Hard; the room is run at income x2.  Each repeat gets its
own seed, so models can be compared on matched maps, seats and room seeds.

    python eval_panel.py --model inputs/model.json --pool inputs/panel.json \\
        --costs inputs/unit-costs.json --out out --workers 30

Writes ``out/games.jsonl`` (one row per game), and ``out/summary.json`` after every
chunk so the run can be watched while it is going.
"""

import argparse
import hashlib
import json
import statistics
import time
from collections import OrderedDict
from pathlib import Path

from rlkit.config import TrainConfig
from rlkit.match import MatchSpec, Matchup, candidate_seat
from rlkit.runner import Runner
from rlkit.util import atomic_json, read_json


def load_panel(path: Path, only: str) -> list[tuple[Matchup, int]]:
    doc = read_json(path) or {}
    entries: list[tuple[Matchup, int]] = []
    for item in doc.get("maps") or []:
        name = str(item.get("name") or Path(str(item["map"])).stem)
        teams = tuple((int(t["spawn"]), str(t["ai"]).strip().lower()) for t in item.get("teams") or ())
        if len(teams) < 2:
            raise SystemExit(f"{name}: teams 至少两席")
        roles = [role for _, role in teams]
        if "candidate" not in roles or not any(role != "candidate" for role in roles):
            raise SystemExit(f"{name}: teams 必须同时有 candidate 与对手")
        if roles.count("candidate") == len(roles):
            raise SystemExit(f"{name}: 全是对手或全是候选")
        spawns = [spawn for spawn, _ in teams]
        if spawns != sorted(spawns) or len(set(spawns)) != len(spawns):
            raise SystemExit(f"{name}: teams 必须按出生点升序且不重复")
        if only and only not in name:
            continue
        entries.append((Matchup(name, str(item["map"]), (spawns[0], spawns[1]), teams),
                        int(item.get("games") or 1)))
    if not entries:
        raise SystemExit(f"面板是空的：{path}")
    return entries


def specs_for(entries: list[tuple[Matchup, int]], seed: int, repeat_each: int | None) -> list[MatchSpec]:
    """每图固定席位、逐局换种子；不轮换座位（面板就是要固定布局）。"""
    specs: list[MatchSpec] = []
    for index, (entry, games) in enumerate(entries):
        spawn, slot = candidate_seat(entry, 0, 0)
        for repeat in range(repeat_each if repeat_each is not None else games):
            specs.append(MatchSpec(entry, spawn, seed + index * 1_000 + repeat, repeat,
                                   candidate_slot=slot))
    return specs


def bucket() -> dict:
    return {"games": 0, "wins": 0, "draws": 0, "losses": 0, "errors": 0,
            "rewards": [], "wall": [], "ticks": []}


def add(target: dict, rec) -> None:
    if rec.error:
        target["errors"] += 1
        return
    target["games"] += 1
    target[{"win": "wins", "draw": "draws", "loss": "losses"}.get(rec.outcome, "losses")] += 1
    target["rewards"].append(rec.reward)
    target["wall"].append(rec.wall_s)
    target["ticks"].append(rec.ticks)


def flatten(name: str, group: dict) -> dict:
    games = group["games"]
    decided = group["wins"] + group["losses"]
    return {
        "name": name,
        "games": games,
        "wins": group["wins"],
        "draws": group["draws"],
        "losses": group["losses"],
        "errors": group["errors"],
        "win_rate_excluding_draws": group["wins"] / decided if decided else None,
        "win_rate_with_half_draws": (group["wins"] + group["draws"] / 2) / games if games else None,
        "mean_reward": statistics.fmean(group["rewards"]) if group["rewards"] else None,
        "median_wall_s": statistics.median(group["wall"]) if group["wall"] else None,
        "median_ticks": statistics.median(group["ticks"]) if group["ticks"] else None,
    }


class EconomyEvidenceRunner(Runner):
    FABRICATORS = ("fabricatorT1", "fabricatorT2", "fabricatorT3")
    ADVANCED = ("mechFlame", "nautilusSubmarine", "nautilusSubmarineLand", "nautilusSubmarineSurface",
                "fireBee", "experimentalHoverTank", "c_experimentalTank", "experimentalDropship",
                "experimentalSpider", "experiementalCarrier")

    def capture_evidence(self, game_dir: Path, record) -> None:
        result = read_json(game_dir / "result.json")
        allies = [str(team) for team in result["perspective"]["allies"]]
        names = (*self.FABRICATORS, "experimentalLandFactory", *self.ADVANCED)
        peaks = dict.fromkeys(names, 0)
        peak_fabricators = 0
        income_curve = []
        next_sample = 0
        digest = hashlib.sha256()
        with (game_dir / "samples.jsonl").open("rb") as samples:
            for line in samples:
                digest.update(line)
                row = json.loads(line)
                own = [row["teams"][team] for team in allies]
                counts = {name: sum(team["types"].get(name, 0) for team in own) for name in names}
                for name, count in counts.items():
                    peaks[name] = max(peaks[name], count)
                peak_fabricators = max(peak_fabricators, sum(counts[name] for name in self.FABRICATORS))
                if row["tick"] >= next_sample:
                    income_curve.append([row["tick"], statistics.fmean(t["incomePerSecond"] for t in own)])
                    next_sample += 18_000
        atomic_json(self.evidence_dir / f"{record.seed}.json", {
            "map": record.map, "seed": record.seed, "allied_teams": len(allies),
            "peak_fabricators_per_team": peak_fabricators / len(allies), "peak_counts": peaks,
            "mean_team_income_by_tick": income_curve, "sample_sha256": digest.hexdigest(),
        })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--costs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=30)
    parser.add_argument("--seed", type=int, default=2026120801)
    parser.add_argument("--only", default="", help="只跑名字里含该子串的地图")
    parser.add_argument("--repeat-each", type=int, default=None, help="覆盖每图局数（冒烟用 1）")
    parser.add_argument("--max-ticks", type=int, default=337_500)
    parser.add_argument("--match-timeout", type=int, default=5400)
    parser.add_argument("--resume", action="store_true", help="跳过 games.jsonl 里已有的 (map, seed)")
    parser.add_argument("--economy-evidence", action="store_true", help="保留每局经济和高等单位的采样摘要")
    args = parser.parse_args()

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    doc = read_json(args.model.resolve())
    if not isinstance(doc, dict) or "meta" not in doc:
        raise SystemExit(f"模型文档不像 Hard-up 参数表：{args.model}")
    panel = load_panel(args.pool.resolve(), args.only)
    specs = specs_for(panel, args.seed, args.repeat_each)

    cfg = TrainConfig(params=args.model.resolve(), pool=args.pool.resolve(), out_dir=out.parent,
                      run_name=out.name, cost_table=args.costs.resolve(), n_workers=args.workers,
                      opponent_id="rwx.original.very-hard", seed=args.seed,
                      max_ticks=args.max_ticks, match_timeout=args.match_timeout,
                      retry_wall_limit=True, income=2.0, scenario="hardupv4",
                      popsize=1, sigma0=0.01, max_generations=1)

    done: set[tuple[str, int]] = set()
    journal = out / "games.jsonl"
    if args.resume and journal.is_file():
        for line in journal.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if not row.get("error"):
                    done.add((row["map"], row["seed"]))
        specs = [s for s in specs if (s.matchup.name, s.seed) not in done]

    total = len(specs)
    print(f"panel: {len(panel)} maps, {total} games to run "
          f"({sum(1 for e, _ in panel)} maps, drop {len(done)} already done), workers {args.workers}",
          flush=True)
    atomic_json(out / "plan.json", {
        "model": str(args.model.resolve()), "pool": str(args.pool.resolve()),
        "seed": args.seed, "workers": args.workers, "income_multiplier": 2.0,
        "opponent": "rwx.original.very-hard", "games": total,
        "panel": [{"name": m.name, "map": m.map, "teams": [list(t) for t in m.teams], "games": n}
                  for m, n in panel],
    })

    if args.economy_evidence:
        runner = EconomyEvidenceRunner(cfg, out)
        runner.evidence_dir = out / "economy"
        runner.evidence_dir.mkdir(exist_ok=True)
    else:
        runner = Runner(cfg, out)
    per_map: "OrderedDict[str, dict]" = OrderedDict((m.name, bucket()) for m, _ in panel)
    overall = bucket()
    errors: list[dict] = []
    started = time.monotonic()
    chunk = max(args.workers * 2, 20)
    rows = journal.open("a", encoding="utf-8")

    try:
        for start in range(0, total, chunk):
            batch = specs[start:start + chunk]
            for rec in runner.run_jobs([(doc, spec) for spec in batch]):
                add(overall, rec)
                add(per_map[rec.map], rec)
                if rec.error:
                    errors.append({"map": rec.map, "seed": rec.seed, "error": rec.error})
                rows.write(json.dumps(rec.to_json(), ensure_ascii=False) + "\n")
            rows.flush()
            elapsed = time.monotonic() - started
            finished = overall["games"] + overall["errors"]
            eta = elapsed / finished * (total - finished) if finished else 0
            summary = {
                "model": str(args.model.resolve()), "pool": str(args.pool.resolve()),
                "seed": args.seed, "workers": args.workers, "income_multiplier": 2.0,
                "opponent": "rwx.original.very-hard",
                "progress": {"finished": finished, "total": total, "errors": len(errors),
                             "elapsed_s": round(elapsed, 1), "eta_s": round(eta, 1)},
                "overall": flatten("all", overall),
                "maps": [flatten(name, group) for name, group in per_map.items()],
                "errors": errors[:40],
            }
            atomic_json(out / "summary.json", summary)
            print(f"[{finished}/{total}] {elapsed/60:.1f} min, eta {eta/60:.1f} min, "
                  f"errors {len(errors)}, win {summary['overall']['win_rate_with_half_draws']}",
                  flush=True)
    finally:
        rows.close()

    print(f"done: {overall['games']} games, {overall['errors']} errors, "
          f"{(time.monotonic() - started)/60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
