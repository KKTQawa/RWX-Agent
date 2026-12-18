"""Continue the 3v3 finalist with CMA-ES on a bounded combat subspace."""

import argparse
from copy import deepcopy
from datetime import datetime
import hashlib
import math
from pathlib import Path
import random
import statistics
import time

import numpy as np

from rlkit.algorithm import CmaEs
from rlkit.config import TrainConfig
from rlkit.match import load_pool
from rlkit.params import ParamCodec, WEIGHT_FLOOR
from rlkit.util import atomic_json, atomic_pickle
from search_crossing import read
from search_hardupv4_team_mix import BASE, TeamMixRunner, economy_ok, paired, summarize
from search_three_maps import preserve
from train_hardupv4 import NormalizedCodec, TeamObjective


PARENT = "b02-14-mixed"
SEED = 2026112615
GENERATIONS = 10
POPULATION = 6
GENERATION_GAMES = 8
VALIDATION_GAMES = 6 * 24 + 3 * 96
OVERNIGHT_MAX_GENERATIONS = 26
COMBAT_WEIGHTS = (
    "c_experimentalTank", "experimentalHoverTank", "fireBee",
    "missileTank", "heavyInterceptor", "mechHeavyMissile", "mechMissile",
    "heavyArtillery", "mechArtillery", "mechLightning", "mechFlame",
    "plasmaTank", "heavyTank", "c_mammothTank",
)
NON_COMBAT_WEIGHTS = {"scout", "experimentalDropship", "experimentalSpider"}


class CombatSpace:
    """Use log2 multipliers around the parent and a local factory-score interval."""

    def __init__(self, parent, active_weights):
        self.parent = parent
        self.active_weights = active_weights
        self.dim = len(active_weights) + 1
        self.low = np.full(self.dim, -1.0)
        self.high = np.full(self.dim, 1.0)
        weights = parent["units"]["weights"]
        for index, key in enumerate(self.active_weights):
            spec = weights[key]
            self.low[index] = max(-1.0, np.log2(max(WEIGHT_FLOOR, spec["min"]) / spec["value"]))
            self.high[index] = min(1.0, np.log2(spec["max"] / spec["value"]))
        factory = parent["buildingScore"]["experimentalFirst"]["value"]
        self.low[-1], self.high[-1] = (0.07 - factory) / 0.05, (0.15 - factory) / 0.05

    def encode(self):
        return np.zeros(self.dim)

    def bounds(self):
        return self.low, self.high

    def decode(self, vector):
        vector = np.clip(vector, self.low, self.high)
        result = deepcopy(self.parent)
        weights = result["units"]["weights"]
        for name, value in zip(self.active_weights, vector[:-1], strict=True):
            weights[name]["value"] = round(float(weights[name]["value"] * 2 ** value), 2)
        factory = result["buildingScore"]["experimentalFirst"]
        step = factory["step"]
        factory["value"] = round(round((factory["value"] + float(vector[-1]) * 0.05) / step) * step, 3)
        return result


class FullSpace:
    """Expose the normalized Hard-up v4 codec as an optimizer space."""

    def __init__(self, codec):
        self.codec = codec
        self.dim = codec.dim

    def encode(self):
        return self.codec.encode()

    def bounds(self):
        return self.codec.bounds()

    def decode(self, vector):
        return self.codec.decode(vector)


def fitness(comparison):
    return (0.8 * comparison["difference"] + 0.2 * min(comparison["by_map"].values())
            - (0.12 if not economy_ok(comparison) else 0.0))


def final_comparison(rows, control):
    report = paired(rows, control)
    rng = np.random.default_rng(SEED)
    draws = [rng.choice(values, size=(30000, len(values))).mean(axis=1)
             for values in report.pop("arrays").values()]
    report["ci95"] = np.quantile(np.mean(draws, axis=0), (0.025, 0.975)).tolist()
    return report


def overnight_budget(history, out, workers, finish_by, generation_games, minimum,
                     maximum=OVERNIGHT_MAX_GENERATIONS, validation_games=VALIDATION_GAMES, fast=False):
    recent = history[-4:]
    duration, walls = [], []
    for row in recent:
        stage = row["stage"]
        elapsed = row.get("elapsed_seconds")
        if elapsed is None:
            elapsed = ((out / f"{stage}.json").stat().st_mtime
                       - (out / f"models-{stage}.json").stat().st_mtime)
        wall = row.get("mean_game_wall_seconds")
        if wall is None:
            records = (out / "records" / stage).glob("[0-9][0-9][0-9][0-9][0-9][0-9].json")
            wall = statistics.fmean(read(record)["wall_s"] for record in records)
        previous_games = row.get("games", 2 * generation_games if fast else generation_games)
        duration.append(max(elapsed, 1) * generation_games / previous_games)
        walls.append(wall)
    generation = statistics.median(duration) * 1.04 if duration else (10 if fast else 18) * 60
    mean_wall = statistics.fmean(walls) if walls else 235
    if fast:
        generation = max(generation, 1.06 * generation_games * mean_wall / workers + 2 * 60)
    reserve = max((72 if fast else 78) * 60, 1.06 * validation_games * mean_wall / workers + 11 * 60)
    now = time.time()
    extra = max(0, math.floor((finish_by - now - reserve) / generation))
    cap = max(minimum, min(maximum, len(history) + extra))
    if (out / "records" / f"gen-{len(history) + 1:02d}" / "manifest.json").exists():
        cap = min(maximum, max(cap, len(history) + 1))
    completed = sum(row.get("games", 2 * generation_games if fast else generation_games) for row in history)
    return {
        "completed_generations": len(history),
        "estimated_generations": cap,
        "estimated_total_games": completed + max(0, cap - len(history)) * generation_games + validation_games,
        "seconds_per_generation": round(generation),
        "validation_reserve_seconds": round(reserve),
        "estimated_finish": now + max(0, cap - len(history)) * generation + reserve,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--gen100", type=Path, required=True)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--costs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(20, 26), default=24)
    parser.add_argument("--all-combat", action="store_true", help="Open all 43 combat-unit weights")
    parser.add_argument("--all-weights", action="store_true", help="Open all 46 unit weights")
    parser.add_argument("--all-parameters", action="store_true",
                        help="Open the full Hard-up v4 model (all knobs and unit weights)")
    parser.add_argument("--popsize", type=int, help="CMA-ES candidates per generation")
    parser.add_argument("--per-model", type=int, help="Games per model per generation (multiple of 4)")
    parser.add_argument("--sigma", type=float, help="Initial CMA-ES step size")
    parser.add_argument("--seed", type=int, help="Optimizer and panel seed")
    parser.add_argument("--generations", type=int, choices=range(3, 201), metavar="3–200",
                        help="Use this fixed number of new CMA-ES updates")
    parser.add_argument("--continue-from", type=Path, help="Start from an existing CMA-ES optimizer checkpoint")
    parser.add_argument("--search-origin", type=Path, help="Original coordinate origin of --continue-from")
    parser.add_argument("--finish-by", help="Local ISO-8601 deadline with offset for an adaptive overnight budget")
    parser.add_argument("--fast-by", help="ISO deadline for four-game updates in a fixed continuation")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if (args.continue_from is None) != (args.search_origin is None):
        parser.error("--continue-from and --search-origin must be used together")
    if args.all_weights and args.all_combat:
        parser.error("--all-weights and --all-combat are mutually exclusive")
    if args.all_parameters and (args.all_weights or args.all_combat):
        parser.error("--all-parameters cannot be combined with a weight-only space")
    if args.all_parameters and args.continue_from is not None:
        parser.error("--all-parameters cannot resume a subspace checkpoint")
    if args.finish_by is not None and (args.generations is not None or args.continue_from is not None):
        parser.error("--finish-by uses the adaptive generation budget")
    fast = args.fast_by is not None
    if fast and (not (args.all_combat or args.all_weights) or args.generations is None
                 or args.continue_from is None or args.finish_by):
        parser.error("--fast-by requires an all-combat or all-weights fixed continuation")
    finish_by = None
    deadline_arg = args.fast_by if fast else args.finish_by
    if deadline_arg is not None:
        try:
            deadline = datetime.fromisoformat(deadline_arg)
            if deadline.utcoffset() is None or not args.all_combat or args.smoke:
                raise ValueError()
        except ValueError:
            parser.error("the deadline needs an ISO timestamp with an offset and an all-combat run")
        finish_by = deadline.timestamp()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / "summary.json").exists():
        return
    fixed_long_run = args.generations is not None or args.continue_from is not None
    seed = SEED + (5000 if args.all_weights else 1000 if args.all_combat else 0)
    population, generations, sigma = (11, 8, 0.20) if (args.all_combat or args.all_weights) else (POPULATION, GENERATIONS, 0.28)
    if args.all_parameters:
        population, sigma = POPULATION, 0.10
    elif args.all_weights:
        population, sigma = POPULATION, 0.15
    if args.popsize is not None:
        population = args.popsize
    if args.sigma is not None:
        sigma = args.sigma
    if args.seed is not None:
        seed = args.seed
    if args.generations is not None:
        generations = args.generations
    if fixed_long_run and args.seed is None:
        seed += 2000
    per_model = 4 if fast else GENERATION_GAMES
    if args.per_model is not None:
        per_model = args.per_model
    if population < 2:
        parser.error("--popsize must be at least 2")
    if per_model < 4 or per_model % 4:
        parser.error("--per-model must be a multiple of 4 (two maps x two sides)")
    shortlist_games = 16 if fast else 24
    validation_games = 6 * shortlist_games + 3 * 96
    generation_games = (population + 1) * per_model
    legacy_generation_games = (population + 1) * GENERATION_GAMES
    planned = generations * generation_games + validation_games
    cfg = TrainConfig(params=args.parent.resolve(), pool=args.pool.resolve(), out_dir=out.parent, run_name=out.name,
                      cost_table=args.costs.resolve(), n_workers=args.workers, opponent_id="rwx.original.very-hard",
                      seed=seed, max_ticks=3000 if args.smoke else 337500, match_timeout=900, retry_wall_limit=True,
                      income=2.0, scenario="hardupv4", popsize=population, sigma0=sigma, max_generations=generations)
    codec, baseline = ParamCodec(cfg.params), ParamCodec(args.gen100.resolve())
    if any(c.dim not in (123, 125) or c.decode(c.encode()) != c.doc for c in (codec, baseline)):
        raise ValueError("expected two reproducible Hard-up v4 model documents")
    if args.all_parameters:
        full_codec = NormalizedCodec(cfg.params.resolve())
        if full_codec.dim != codec.dim or full_codec.decode(full_codec.encode()) != codec.doc:
            raise ValueError("full model codec does not recover the finalist")
        space = FullSpace(full_codec)
        active_weights = ()
        active_axes = [*(".".join(knob.path) for knob in codec.knobs), *codec.active]
    else:
        if args.all_weights:
            active_weights = tuple(codec.active)
            if len(active_weights) != 46:
                raise ValueError("expected 46 unit weights in the expanded model")
        elif args.all_combat:
            active_weights = tuple(unit for unit in codec.active if unit not in NON_COMBAT_WEIGHTS)
            if len(active_weights) != 43:
                raise ValueError("expected 43 combat weights in the expanded model")
        else:
            active_weights = COMBAT_WEIGHTS
        space = CombatSpace(codec.doc, active_weights)
        active_axes = [*active_weights, "buildingScore.experimentalFirst"]
    parent_id, initial_optimizer, initial_generation = "starting-" + cfg.params.stem, None, 0
    optimizer_inputs = ()
    if args.continue_from is not None:
        origin = ParamCodec(args.search_origin.resolve())
        if origin.active != codec.active:
            raise ValueError("search origin unit axes differ from the finalist")
        space = CombatSpace(origin.doc, active_weights)
        initial_optimizer = CmaEs.resume(args.continue_from.resolve())
        strategy = initial_optimizer._strategy
        stored_bounds = np.asarray(strategy.boundary_handler.bounds, dtype=float)
        if (len(initial_optimizer.mean) != space.dim or strategy.popsize != population
                or not np.array_equal(stored_bounds, np.asarray(space.bounds()))
                or space.decode(initial_optimizer.phenotype_mean) != codec.doc):
            raise ValueError("continuation checkpoint does not recover the finalist and its search settings")
        initial_generation = strategy.countiter
        cfg.sigma0 = initial_optimizer.sigma
        parent_id = "starting-" + cfg.params.stem
        optimizer_inputs = (origin.path, args.continue_from.resolve())
    elif space.decode(space.encode()) != codec.doc:
        raise ValueError("zero offset does not recover the finalist exactly")
    pool = load_pool(cfg.pool)
    if [(entry.name, [spawn for spawn, _ in entry.teams]) for entry in pool] != [
            ("Kingdoms (10p)", [1, 2, 3, 4, 9, 10]), ("Crossing Large (10p)", [1, 2, 7, 8, 9, 10])]:
        raise ValueError("unexpected 3v3 pool")
    inputs = (cfg.params, baseline.path, cfg.pool, cfg.cost_table, *optimizer_inputs,
              *(Path(entry.map) for entry in pool))
    preserve(out / "inputs.json", {
        "config": cfg.to_json(), "model_dimensions": codec.dim,
        "active_axes": active_axes,
        "sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs},
        **({"starting_optimizer_generation": initial_generation, "parent_id": parent_id} if optimizer_inputs else {}),
    })
    deadline_path = out / "deadline.json"
    minimum = 3 if fast else generations
    maximum = generations if fast else OVERNIGHT_MAX_GENERATIONS
    if finish_by is not None:
        preserve(deadline_path, {"finish_by": finish_by, "min_generations": minimum,
                                 "max_generations": maximum,
                                 **({"games_per_model": per_model, "validation_games": validation_games} if fast else {})})
    elif deadline_path.exists():
        raise ValueError("resume this run with its original deadline option")
    objective = TeamObjective(cfg, codec, None, random.Random(seed))
    runner = TeamMixRunner(cfg, out)
    control_docs = {parent_id: codec.doc, BASE: baseline.doc}
    completed = 0

    def panel(stage, docs, round_index, games, total=None):
        nonlocal completed
        block_size = 50_000 if fixed_long_run else 1_000_000
        seed_base = 2_125_000_000 if fixed_long_run else (2_090_000_000 if args.all_combat else 2_050_000_000)
        start = seed_base + round_index * block_size
        rng = random.Random(seed + round_index)
        specs = [spec for batch in range(games // 4)
                 for spec in objective._panel(rng, (start, start + block_size), batch)]
        preserve(out / f"models-{stage}.json", docs)
        groups = runner.evaluate_groups(stage, [(stage, list(docs), specs)], docs, completed,
                                        planned if total is None else total)
        results = groups[stage]
        completed += sum(map(len, results.values()))
        return results

    checkpoint = out / "optimizer.pkl"
    if checkpoint.exists():
        optimizer = CmaEs.resume(checkpoint)
        if len(optimizer.mean) != space.dim:
            raise ValueError("optimizer checkpoint requires its original parameter space; start a new run from model weights")
        state = optimizer.resumed_state
        history = state["history"]
        completed = sum(row.get("games", legacy_generation_games) for row in history)
    else:
        optimizer = initial_optimizer or CmaEs(space, cfg.popsize, cfg.sigma0, cfg.seed, cfg.max_generations)
        if initial_optimizer is not None:
            optimizer._strategy.opts.set({"maxiter": initial_generation + generations})
        history = []

    if args.smoke:
        vector = optimizer.ask()[0]
        docs = {**control_docs, "sample": space.decode(vector)}
        panel("smoke", docs, generations + 3 if fixed_long_run else 30, 4, 12)
        return

    training_stop = out / "training-stop.json"
    if finish_by is not None and not fast:
        optimizer._strategy.opts.set({"maxiter": OVERNIGHT_MAX_GENERATIONS})
    while not training_stop.exists():
        if finish_by is not None:
            projection = overnight_budget(history, out, cfg.n_workers, finish_by, generation_games, minimum,
                                          maximum, validation_games, fast)
            atomic_json(out / "budget.json", projection)
            planned = projection["estimated_total_games"]
            cap = projection["estimated_generations"]
            print(f"budget: {len(history)}/{cap} estimated generations, {planned} planned games, "
                  f"{projection['validation_reserve_seconds'] / 60:.0f} min reserved for validation", flush=True)
        else:
            cap = generations
        if len(history) >= cap:
            atomic_json(training_stop, {"generations": len(history), "games": completed + validation_games})
            break
        generation = len(history) + 1
        # Pickle restores pycma's RandomState separately from numpy's process-global stream.
        np.random.seed(seed + generation)
        optimizer._strategy.sm.randn.__self__.seed(seed + generation)
        vectors = optimizer.ask()
        stage = f"gen-{generation:02d}"
        candidates = {f"{stage}-{index + 1:02d}": space.decode(vector) for index, vector in enumerate(vectors)}
        started = time.monotonic()
        existing_manifest = out / "records" / stage / "manifest.json"
        stage_games = per_model
        if fast and existing_manifest.exists() and len(read(existing_manifest)) == legacy_generation_games:
            stage_games = GENERATION_GAMES
            planned += legacy_generation_games - generation_games
        results = panel(stage, {parent_id: codec.doc, **candidates}, generation, stage_games)
        elapsed = time.monotonic() - started
        comparisons = {name: paired(results[name], results[parent_id]) for name in candidates}
        scores = [fitness(comparison) for comparison in comparisons.values()]
        optimizer.tell(vectors, [-score for score in scores])
        winner = max(candidates, key=lambda name: fitness(comparisons[name]))
        history.append({"stage": stage, "winner": winner, "fitness": max(scores), "sigma": optimizer.sigma,
                        "difference": comparisons[winner]["difference"], "by_map": comparisons[winner]["by_map"],
                        "elapsed_seconds": elapsed,
                        "games": (population + 1) * stage_games,
                        "mean_game_wall_seconds": statistics.fmean(row.wall_s for rows in results.values()
                                                                   for row, _ in rows)})
        atomic_pickle(checkpoint, {"es": optimizer._strategy, "history": history})
        atomic_json(out / "history.json", history)
        print(f"CMA-ES {stage}: {winner}, paired delta {comparisons[winner]['difference']:+.1%}, "
              f"sigma {optimizer.sigma:.3f}", flush=True)

    stop = read(training_stop)
    if stop["generations"] != len(history):
        raise RuntimeError("training stop marker does not match the optimizer checkpoint")
    generations, planned = len(history), stop["games"]
    early, middle = generations // 3, 2 * generations // 3
    champions = [max(section, key=lambda row: row["fitness"]) for section in
                 (history[:early], history[early:middle], history[middle:])]
    shortlist = {**control_docs, **{row["winner"]: read(out / f"models-{row['stage']}.json")[row["winner"]]
                                     for row in champions},
                 "cma-mean": space.decode(optimizer.phenotype_mean)}
    trials = panel("shortlist", shortlist, generations + 1, shortlist_games)
    candidates = [name for name in shortlist if name not in control_docs]
    finalist = max(candidates, key=lambda name: fitness(paired(trials[name], trials[parent_id])))
    final_docs = {**control_docs, finalist: shortlist[finalist]}
    final = panel("final", final_docs, generations + 2, 96)
    reports = {control: final_comparison(final[finalist], final[control]) for control in control_docs}

    def qualifies(report):
        return report["difference"] >= 0.05 and report["ci95"][0] > 0 and economy_ok(report)

    evolution = (finalist if qualifies(reports[parent_id]) and min(reports[parent_id]["by_map"].values()) >= -0.05
                 else parent_id)
    gen100_maps = reports[BASE]["by_map"]
    selected = finalist if (qualifies(reports[BASE]) and gen100_maps["Crossing Large (10p)"] > 0
                            and gen100_maps["Kingdoms (10p)"] >= -0.05) else BASE
    if completed != planned:
        raise RuntimeError(f"expected {planned} completed games, got {completed}")
    atomic_json(out / "evolved.json", final_docs[evolution])
    atomic_json(out / "selected.json", final_docs[selected])
    atomic_json(out / "summary.json", {"finalist": finalist, "evolution": evolution, "selected": selected,
                                       "games": completed, "comparisons": reports,
                                       "final": {name: summarize(rows) for name, rows in final.items()}})
    atomic_json(out / "status.json", {"stage": "complete", "completed": completed, "planned_total": planned,
                                      "workers": cfg.n_workers, "selected": selected, "updated_at": time.time()})
    print(f"complete: {completed} valid games; evolution {evolution}; overall {selected}", flush=True)


if __name__ == "__main__":
    main()
