"""Search Gen100's unit mix on the fixed Kingdoms / Crossing Large 3v3 pool."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import random
import statistics
import time

import numpy as np

from rlkit.config import TrainConfig
from rlkit.match import load_pool
from rlkit.params import ParamCodec
from rlkit.scoring import unit_kind
from rlkit.util import atomic_json
from search_crossing import SearchRunner, read
from search_three_maps import preserve
from train_hardupv4 import TeamObjective


SEED = 2026112609
BASE = "gen100"
PLANNED = 1024
MILESTONES = (8, 12, 16)
EXPERIMENTAL = {"c_experimentalTank": (0.18, 0.35, 0.65, 0.95),
                "experimentalHoverTank": (0.08, 0.18, 0.35, 0.6),
                "fireBee": (0.25, 0.45, 0.75, 1.1)}
COUNTERS = (
    ("heavyArtillery", "mechArtillery", "c_artillery"),
    ("mechFlame", "mechLightning", "mechLaser", "mechMinigun"),
    ("mechHeavyMissile", "mechMissile", "missileTank", "heavyInterceptor"),
    ("heavyTank", "c_mammothTank", "plasmaTank", "c_laserTank", "heavyHoverTank"),
)
FLANKS = (("aaBeamGunship", "bomber", "missileAirship", "heavyInterceptor", "gunShip",
           "c_helicopter", "lightGunship", "c_interceptor", "amphibiousJet"),
          ("heavyBattleship", "heavyAAShip", "heavyMissileShip", "heavySub",
           "battleShip", "missileShip", "attackSubmarine", "gunBoat", "lightSub",
           "experiementalCarrier", "nautilusSubmarine", "nautilusSubmarineLand"))
SUPPORT = {"combatengineer", "mechengineer", "hovercraft", "dropship", "experimentalspider",
           "experimentaldropship", "scout", "spydrone", "robotcrab", "robotcrabwater"}


class TeamMixRunner(SearchRunner):
    def _command(self, env, slots, spec, params_path, game_dir, spec_path):
        env["sampling"]["includeCompletedUnitTypes"] = True
        return super()._command(env, slots, spec, params_path, game_dir, spec_path)

    def capture_evidence(self, game_dir, record):
        result = read(game_dir / "result.json")
        allies = result["perspective"]["allies"]
        enemies = result["perspective"]["enemies"]
        actual = {row["teamId"]: row["aiDifficulty"] for row in result["teams"]}
        expected = {**dict.fromkeys(allies, 20), **dict.fromkeys(enemies, 2)}
        if len(allies) != 3 or len(enemies) != 3 or actual != expected:
            record.error = f"expected 3 Hard-up vs 3 Very Hard, got {actual}"
            return
        first = {str(team): dict(credit_ms=None, factory_ms=None, experimental_ms=None) for team in allies}
        economy = {}
        seen = False
        with (game_dir / "samples.jsonl").open(encoding="utf-8") as stream:
            for line in stream:
                sample = json.loads(line)
                now = sample["gameMs"]
                teams = sample["teams"]
                for team, clocks in first.items():
                    row = teams[team]
                    types = row["completedTypes"]
                    for key, present in (("credit_ms", row["credits"] > 15000),
                                         ("factory_ms", "experimentalLandFactory" in types),
                                         ("experimental_ms", any(unit in types for unit in EXPERIMENTAL))):
                        if clocks[key] is None and present:
                            clocks[key] = now
                seen = True
                for minute in MILESTONES:
                    if str(minute) not in economy and now >= minute * 60000:
                        own = [teams[str(team)] for team in allies]
                        economy[str(minute)] = {
                            "income": sum(team["incomePerSecond"] for team in own),
                            "extractors": sum(count for team in own for unit, count in team["completedTypes"].items()
                                              if "extractor" in unit.lower()),
                            "combat_value": sum(count * self.costs.get(unit.lower(), self.cfg.default_unit_cost)
                                                for team in own for unit, count in team["completedTypes"].items()
                                                if unit_kind(unit) == "unit" and unit.lower() not in SUPPORT),
                        }
                if now >= 1200000 and all(all(t is not None for t in clocks.values()) for clocks in first.values()):
                    break
        if not seen:
            record.error = "no sampled rollout evidence"
            return
        atomic_json(self.cache / f"{record.batch:06d}-evidence.json", {"first": first, "economy": economy})

    def evaluate_groups(self, stage, groups, docs, offset, planned):
        self.cache = self.out / "records" / stage
        self.cache.mkdir(parents=True, exist_ok=True)
        slots = ((group, name, spec) for group, names, specs in groups for name in names for spec in specs)
        jobs = [(group, name, replace(spec, batch=index)) for index, (group, name, spec) in enumerate(slots)]
        manifest = [{"group": group, "model": name, "map": spec.matchup.name, "path": spec.matchup.map,
                     "teams": list(map(list, spec.matchup.teams)), "seed": spec.seed, "spawn": spec.candidate_spawn}
                    for group, name, spec in jobs]
        preserve(self.cache / "manifest.json", manifest)
        self.offset, self.target, self.planned_total = offset, len(jobs), planned
        self.completed = sum((self.cache / f"{i:06d}.json").is_file() for i in range(self.target))
        self.progress()
        started = time.monotonic()
        order = list(range(len(jobs)))
        random.Random(SEED + offset).shuffle(order)
        rows = self.run_jobs([(docs[jobs[i][1]], jobs[i][2]) for i in order])
        results = defaultdict(lambda: defaultdict(list))
        for index, row in sorted(zip(order, rows), key=lambda item: item[0]):
            group, model, spec = jobs[index]
            if row.error or row.outcome not in {"win", "draw", "loss"} or (
                    row.batch, row.map, row.seed, row.candidate_spawn) != (
                    index, spec.matchup.name, spec.seed, spec.candidate_spawn):
                atomic_json(self.out / f"failure-{stage}.json", {"job": manifest[index], "record": row.to_json()})
                raise RuntimeError(f"{stage} failed at job {index}: {row.error}")
            evidence = read(self.cache / f"{index:06d}-evidence.json")
            results[group][model].append((row, evidence))
        atomic_json(self.out / f"{stage}.json",
                    {group: {name: summarize(rows) for name, rows in models.items()}
                     for group, models in results.items()})
        print(f"{stage}: {self.target} valid games, {time.monotonic() - started:.1f}s", flush=True)
        return results


def summarize(rows):
    outcomes = Counter(row.outcome for row, _ in rows)
    maps = sorted({row.map for row, _ in rows})
    clocks = [seat for _, evidence in rows for seat in evidence["first"].values()]
    return {"games": len(rows), "wins": outcomes["win"], "draws": outcomes["draw"], "losses": outcomes["loss"],
            "score": statistics.fmean(row.win for row, _ in rows),
            "score_by_map": {name: statistics.fmean(row.win for row, _ in rows if row.map == name) for name in maps},
            "milestones_before_20": {event: sum(seat[event] is not None and seat[event] <= 1200000
                                               for seat in clocks) / len(clocks) for event in clocks[0]},
            "median_first_ms": {event: statistics.median(times) if times else None
                                for event in clocks[0]
                                for times in [[seat[event] for seat in clocks if seat[event] is not None]]}}


def paired(rows, baseline):
    def index(records):
        return {(row.map, row.seed, row.candidate_spawn): (row, evidence) for row, evidence in records}

    challenger, control = index(rows), index(baseline)
    if challenger.keys() != control.keys() or not len(challenger) == len(rows) == len(baseline):
        raise ValueError("comparison requires identical map, spawn and seed coverage")
    margins = defaultdict(lambda: defaultdict(list))
    economy = defaultdict(lambda: defaultdict(list))
    for (name, seed, spawn), (row, evidence) in challenger.items():
        base_row, base_evidence = control[(name, seed, spawn)]
        margins[name][seed].append(row.win - base_row.win)
        for minute, sample in evidence["economy"].items():
            reference = base_evidence["economy"].get(minute, {})
            for metric, value in sample.items():
                if reference.get(metric, 0) > 0:
                    economy[minute][metric].append(value / reference[metric] - 1)
    arrays = {name: np.array([statistics.fmean(values) for values in seeds.values()])
              for name, seeds in sorted(margins.items())}
    by_map = {name: float(values.mean()) for name, values in arrays.items()}
    return {"difference": statistics.fmean(by_map.values()), "by_map": by_map, "arrays": arrays,
            "economy": {minute: {key: {"median_change": statistics.median(values), "pairs": len(values)}
                                 for key, values in metrics.items()} for minute, metrics in economy.items()}}


def economy_ok(comparison):
    for metric in ("income", "extractors"):
        regressions = sum(m.get(metric, {}).get("pairs", 0) >= 4
                          and m[metric]["median_change"] < -0.10 for m in comparison["economy"].values())
        if regressions >= 2:
            return False
    return True


def set_weight(doc, unit, weight):
    slot = doc["units"]["weights"][unit]
    slot["value"] = round(min(slot["max"], max(slot["min"], weight)), 2)


def diagnostic_configs(base):
    exp, tech = deepcopy(base), deepcopy(base)
    for unit, value in zip(EXPERIMENTAL, (0.35, 0.18, 0.45), strict=True):
        set_weight(exp, unit, value)
    tech["buildingScore"]["experimentalFirst"]["value"] = 0.12
    both = deepcopy(exp)
    both["buildingScore"]["experimentalFirst"]["value"] = 0.12
    return {"diagnostic-experimental": exp, "diagnostic-factory": tech, "diagnostic-both": both}


def variant(base, rng, family, ordinal, refined, allow_tech):
    doc = deepcopy(base)
    weights = doc["units"]["weights"]
    if family in {"experimental", "mixed"}:
        for unit in rng.sample(list(EXPERIMENTAL), rng.randint(1, 3)):
            target = rng.choice(EXPERIMENTAL[unit])
            if refined:
                prior = weights[unit]["value"]
                target = rng.choice((target, max(prior, 0.04) * rng.uniform(0.65, 1.65)))
            set_weight(doc, unit, target)
    if family in {"counter", "mixed", "flank"}:
        axes = FLANKS[ordinal % len(FLANKS)] if family == "flank" else COUNTERS[ordinal % len(COUNTERS)]
        for unit in rng.sample(list(axes), rng.randint(2, min(4, len(axes)))):
            prior = weights[unit]["value"]
            multiplier = rng.choice((0.55, 0.78, 1.35, 1.7, 2.2)) if refined else rng.choice((0.5, 0.7, 1.5, 2, 2.8))
            set_weight(doc, unit, max(prior, 0.10) * multiplier)
    if allow_tech and family in {"experimental", "mixed"} and ordinal % 2 == 0:
        doc["buildingScore"]["experimentalFirst"]["value"] = 0.12
    return doc


def wave(docs, parents, first_group, allow_tech):
    seen = {json.dumps(doc, sort_keys=True) for doc in docs.values()}
    groups = []
    for block, parent in enumerate(parents, first_group):
        rng = random.Random(SEED + 100 + block)
        names = []
        families = ["experimental"] * 4 + ["counter"] * 5 + ["mixed"] * 5 + ["flank"] * 2
        for ordinal, family in enumerate(families):
            name = f"b{block + 1:02d}-{ordinal + 1:02d}-{family}"
            for _ in range(200):
                doc = variant(docs[parent], rng, family, ordinal + block, first_group > 0, allow_tech)
                signature = json.dumps(doc, sort_keys=True)
                if signature not in seen:
                    docs[name] = doc
                    names.append(name)
                    seen.add(signature)
                    break
            else:
                raise RuntimeError(f"could not generate a distinct candidate for {name}")
        groups.append((f"block-{block + 1:02d}", [BASE, *names], block))
    return groups


def ranked(models):
    comparisons = {name: paired(rows, models[BASE]) for name, rows in models.items() if name != BASE}
    return sorted(comparisons, key=lambda name: (
        -comparisons[name]["difference"],
        -comparisons[name]["by_map"].get("Crossing Large (10p)", -1),
        -economy_ok(comparisons[name]),
        -statistics.fmean(row.reward for row, _ in models[name]), name))


def promote(models):
    leader, *others = ranked(models)
    counts = summarize(models[BASE])["milestones_before_20"]

    def mechanism(name):
        stages = summarize(models[name])["milestones_before_20"]
        comparison = paired(models[name], models[BASE])
        return (economy_ok(comparison), stages["experimental_ms"] - counts["experimental_ms"],
                statistics.fmean(row.trade for row, _ in models[name]), comparison["difference"])

    return [leader, max(others, key=mechanism)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--params", type=Path, required=True)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--costs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(20, 26), default=24)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / "summary.json").exists():
        return
    cfg = TrainConfig(params=args.params.resolve(), pool=args.pool.resolve(), out_dir=out.parent, run_name=out.name,
                      cost_table=args.costs.resolve(), n_workers=args.workers, opponent_id="rwx.original.very-hard",
                      seed=SEED, max_ticks=3000 if args.smoke else 337500, match_timeout=900, retry_wall_limit=True,
                      income=2.0, scenario="hardupv4")
    codec = ParamCodec(cfg.params)
    if codec.dim not in (123, 125) or len(codec.active) != 46 or codec.decode(codec.encode()) != codec.doc:
        raise ValueError("expected an exactly reproducible full Hard-up v4 model")
    entries = load_pool(cfg.pool)
    if len(entries) != 2 or any(Counter(role for _, role in match.teams) !=
                                {"candidate": 3, "opponent": 3} for match in entries):
        raise ValueError("expected two maps with fixed 3v3 layouts")
    preserve(out / "inputs.json", {"config": cfg.to_json(),
                                  "sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                                             for path in (cfg.params, cfg.pool, cfg.cost_table,
                                                          *(Path(entry.map) for entry in entries))}})
    objective = TeamObjective(cfg, codec, None, random.Random(SEED))
    runner = TeamMixRunner(cfg, out)
    docs = {BASE: codec.doc, **diagnostic_configs(codec.doc)}
    completed = 0

    def specs(block, games):
        start = 2_000_000_000 + block * 1_000_000
        rng = random.Random(SEED + block)
        return [spec for batch in range(games // 4)
                for spec in objective._panel(rng, (start, start + 1_000_000), batch)]

    def evaluate(stage, blocks, games):
        nonlocal completed
        names = {model for _, models, _ in blocks for model in models}
        preserve(out / f"models-{stage}.json", {name: docs[name] for name in sorted(names)})
        result = runner.evaluate_groups(stage, [(name, models, specs(block, games)) for name, models, block in blocks],
                                        docs, completed, 8 if args.smoke else PLANNED)
        completed += sum(len(rows) for group in result.values() for rows in group.values())
        return result

    def panel(stage, names, block, games):
        return evaluate(stage, [(stage, names, block)], games)[stage]

    if args.smoke:
        panel("smoke", [BASE, "diagnostic-both"], 20, 4)
        return
    diagnosis = panel("diagnosis", list(docs), 8, 8)
    tech_pairs = (("diagnostic-factory", BASE), ("diagnostic-both", "diagnostic-experimental"))
    allow_tech = any(
        summarize(diagnosis[tech])["milestones_before_20"]["factory_ms"]
        > summarize(diagnosis[plain])["milestones_before_20"]["factory_ms"]
        and paired(diagnosis[tech], diagnosis[plain])["difference"] >= 0
        and economy_ok(paired(diagnosis[tech], diagnosis[plain])) for tech, plain in tech_pairs)
    first = evaluate("search-1", wave(docs, [BASE] * 4, 0, allow_tech), 4)
    leaders = [promote(models) for models in first.values()]
    parents = [leader if paired(models[leader], models[BASE])["difference"] >= 0 else alternative
               for models, (leader, alternative) in zip(first.values(), leaders, strict=True)]
    second = evaluate("search-2", wave(docs, parents, 4, allow_tech), 4)
    sixteen = [name for pair in leaders for name in pair] + [
        name for models in second.values() for name in promote(models)]
    rescreen = panel("rescreen", [BASE, *sixteen], 9, 8)
    shortlist = panel("shortlist", [BASE, *ranked(rescreen)[:4]], 10, 24)
    challenger = ranked(shortlist)[0]
    final = panel("final", [BASE, challenger], 11, 96)
    comparison = paired(final[challenger], final[BASE])
    rng = np.random.default_rng(SEED)
    draws = [rng.choice(data, size=(30000, len(data))).mean(axis=1)
             for data in comparison.pop("arrays").values()]
    ci = np.quantile(np.mean(draws, axis=0), (0.025, 0.975)).tolist()
    maps = comparison["by_map"]
    selected = challenger if (comparison["difference"] >= 0.05 and ci[0] > 0
                              and maps["Crossing Large (10p)"] > 0 and maps["Kingdoms (10p)"] >= -0.05
                              and economy_ok(comparison)) else BASE
    if completed != PLANNED:
        raise RuntimeError(f"expected {PLANNED} completed games, got {completed}")
    atomic_json(out / "selected.json", docs[selected])
    atomic_json(out / "summary.json", {"selected": selected, "challenger": challenger, "games": completed,
                                       "factory_branch": allow_tech, "comparison": comparison, "ci95": ci,
                                       "final": {name: summarize(rows) for name, rows in final.items()}})
    atomic_json(out / "status.json", {"stage": "complete", "completed": completed, "planned_total": PLANNED,
                                      "workers": cfg.n_workers, "selected": selected, "updated_at": time.time()})
    print(f"complete: {completed} valid games; selected {selected}", flush=True)


if __name__ == "__main__":
    main()
