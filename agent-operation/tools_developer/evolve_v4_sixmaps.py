"""CMA-ES over the fixed six-map or mixed 5v5 Hard-up v4 panel.

Each map's rewards are averaged first, then the map means are averaged into the fitness. Every
``--eval-every`` generations the panel is replayed for the
start model, the CMA mean and the best candidate so far.
"""

import argparse
import dataclasses
import hashlib
import random
import shutil
import statistics
import time
from pathlib import Path

import numpy as np

from rlkit.algorithm import CmaEs
from rlkit.config import TrainConfig
from rlkit.match import MatchSpec, candidate_seat, load_pool
from rlkit.params import ParamCodec
from rlkit.runner import Runner
from rlkit.util import atomic_json, atomic_pickle, read_json
from train_hardupv4 import NormalizedCodec

PANEL = ("[z;p10]Crossing Large (10p)", "[z;p10]Wetlands (10p)", "[p8]Volcano Crater(8p)",
         "[z;p10]Kingdoms (10p) [by Vulkan]", "水田2P", "看门狗两岸4p")
MIXED_PANEL = (PANEL[0], "[z;p10]Two Sides Remake (10p)")
IMPOSSIBLE = "rwx.original.impossible"


class PanelCodec(NormalizedCodec):
    """Normalized codec plus the cross-field invariants RwxOriginalAiTuning enforces.

    The engine rejects a document outright when these overlap, and the failure surfaces
    as ``RWX_ROLLOUT_ERROR config=null`` before the match even starts (task-435/437).
    Every repair only fires on values the search pushed into an illegal combination, so
    a document that is already legal decodes unchanged.
    """

    def decode(self, vector):
        doc = super().decode(vector)
        reference = doc["reference"]
        credits = reference["attackCreditThresholds"]
        cap = reference["reclaimScoreCap"]["value"]
        low, high = credits["lowScore"], credits["highScore"]
        high_credits, low_credits = credits["highCredits"], credits["lowCredits"]
        # production thresholds must stay ordered: highCredits > lowCredits, highScore < lowScore <= cap
        if low["value"] > cap:
            low["value"] = round(max(low["min"], cap - 0.05), 2)
        if high["value"] >= low["value"]:
            high["value"] = round(max(high["min"], low["value"] - 0.05), 2)
        if high_credits["value"] <= low_credits["value"]:
            high_credits["value"] = round(min(high_credits["max"], low_credits["value"] + 50), 2)
        if high_credits["value"] <= low_credits["value"]:
            low_credits["value"] = round(max(low_credits["min"], high_credits["value"] - 50), 2)
        return doc


def specs_for(entries, generation, games_per_map, rotate_impossible=False):
    """Give every candidate the same seating and room seeds within a generation."""
    specs = []
    for index, entry in enumerate(entries):
        spawn, slot = candidate_seat(entry, 0, 0)
        impossible_count = sum(role == IMPOSSIBLE for _, role in entry.teams)
        enemy_spawns = [seat for seat, role in entry.teams if role != "candidate"]
        for repeat in range(games_per_map):
            seed = 7_000_000 + generation * 100_000 + index * 1_000 + repeat
            layout = entry
            if rotate_impossible and impossible_count:
                rotation = (generation - 1) * games_per_map + repeat
                impossible_spawns = {
                    enemy_spawns[(rotation + offset) % len(enemy_spawns)]
                    for offset in range(impossible_count)
                }
                teams = tuple(
                    (seat, IMPOSSIBLE if seat in impossible_spawns
                     else "opponent" if role == IMPOSSIBLE else role)
                    for seat, role in entry.teams
                )
                layout = dataclasses.replace(entry, teams=teams)
            specs.append(MatchSpec(layout, spawn, seed, 0, candidate_slot=slot))
    return specs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--params", type=Path, required=True, help="Hard-up v4 start model (123 or 125 axes)")
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--mixed-5v5", action="store_true",
                        help="Run Crossing and Two Sides 5v5 with the pool's rotating Impossible seats")
    parser.add_argument("--costs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(4, 33), default=16)
    parser.add_argument("--popsize", type=int, default=18)
    parser.add_argument("--sigma", type=float, default=0.06)
    parser.add_argument("--generations", type=int, choices=range(3, 201), default=200)
    parser.add_argument("--games-per-map", type=int, default=6)
    parser.add_argument("--eval-every", type=int, default=25)
    parser.add_argument("--snapshot-every", type=int, default=25)
    parser.add_argument("--match-timeout", type=int, default=5400)
    parser.add_argument("--seed", type=int, default=2026112901)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / "summary.json").exists():
        print("already complete")
        return

    cfg = TrainConfig(params=args.params.resolve(), pool=args.pool.resolve(), out_dir=out.parent,
                      run_name=out.name, cost_table=args.costs.resolve(), n_workers=args.workers,
                      opponent_id="rwx.original.very-hard", seed=args.seed,
                      max_ticks=3000 if args.smoke else 337500, match_timeout=args.match_timeout,
                      retry_wall_limit=True, income=2.0, scenario="hardupv4",
                      popsize=args.popsize, sigma0=args.sigma, max_generations=args.generations)
    space = PanelCodec(cfg.params)
    baseline = ParamCodec(cfg.params)
    if space.dim not in (123, 125) or len(baseline.active) != 46 or space.decode(space.encode()) != baseline.doc:
        raise ValueError("start model must round-trip as a 123- or 125-dimensional v4 document")
    entries = load_pool(cfg.pool)
    expected_panel = MIXED_PANEL if args.mixed_5v5 else PANEL
    if tuple(entry.name for entry in entries) != expected_panel:
        raise ValueError(f"unexpected panel: {[entry.name for entry in entries]}")
    if any(not entry.is_team_game for entry in entries):
        raise ValueError("every panel entry needs an explicit teams layout")
    for entry in entries:
        roles = [role for _, role in entry.teams]
        if args.mixed_5v5:
            enemy_count = roles.count("opponent") + roles.count(IMPOSSIBLE)
            if (roles.count("candidate") != 5 or enemy_count != 5
                    or sorted(seat for seat, _ in entry.teams) != list(range(1, 11))):
                raise ValueError(f"{entry.name}: incompatible 5v5 layout")
        elif roles.count("candidate") != roles.count("opponent"):
            raise ValueError(f"{entry.name}: candidate and opponent seats must match")
        if not (out.parent / entry.map).is_file():
            raise FileNotFoundError(out.parent / entry.map)
    games_per_map = 2 if args.smoke else args.games_per_map
    maps = [entry.name for entry in entries]
    inputs = (cfg.params, cfg.pool, cfg.cost_table, *(Path(entry.map) for entry in entries))
    atomic_json(out / "inputs.json", {
        "config": cfg.to_json(), "active_axis_count": len(baseline.active),
        "games_per_map": games_per_map,
        "rotate_impossible": args.mixed_5v5,
        "panel": [{"name": e.name, "map": e.map, "teams": list(map(list, e.teams))} for e in entries],
        "sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs},
    })

    runner = Runner(cfg, out)
    probe_cfg = dataclasses.replace(cfg, max_ticks=120, match_timeout=300, n_workers=1)
    probe_runner = Runner(probe_cfg, out / "probe")
    probe_spec = specs_for(entries, 1, 1, rotate_impossible=True)[0] if args.mixed_5v5 else (
        MatchSpec(entries[4], 1, 11, 0, candidate_slot=0)
    )
    completed = 0

    def playable(doc):
        """One tiny game: the engine rejects an illegal document before the match starts."""
        return not probe_runner.run_jobs([(doc, probe_spec)])[0].error

    def resample(strategy):
        """Draw one more member of the current CMA distribution (mean, sigma^2 C)."""
        z = np.random.standard_normal(strategy.N)
        x = strategy.mean + strategy.sigma * (strategy.B @ (strategy.D * z))
        return strategy.gp.pheno(x, into_bounds=strategy.boundary_handler.repair)

    def score_rows(rows, dropped):
        by_map = {}
        for map_name in maps:
            values = [row.reward for row in rows if row.map == map_name]
            if values:
                by_map[map_name] = statistics.fmean(values)
        if args.mixed_5v5 and len(rows) != len(maps) * games_per_map:
            return None
        if len(rows) < 3 or len(by_map) < len(maps) - 2:
            return None
        outcomes = [row.outcome for row in rows]
        return {
            "reward": statistics.fmean(by_map.values()), "by_map": by_map,
            "games": len(rows), "dropped": dropped,
            "wins": outcomes.count("win"),
            "draws": outcomes.count("draw"), "losses": outcomes.count("loss"),
            "mean_wall_s": statistics.fmean(row.wall_s for row in rows),
        }

    def panel(stage, docs, generation, vectors=None):
        nonlocal completed
        specs = specs_for(entries, generation, games_per_map, rotate_impossible=args.mixed_5v5)
        jobs = [(name, doc, spec) for name, doc in docs.items() for spec in specs]
        started = time.monotonic()
        records = runner.run_jobs([(doc, spec) for _, doc, spec in jobs])
        # A game that dies on startup is replayed with the same spec; the document is
        # what makes it deterministic, so a candidate with no valid game left gets
        # regenerated from the same distribution instead of killing the generation.
        for attempt in range(2):
            bad = [index for index, record in enumerate(records) if record.error]
            if not bad:
                break
            print(f"{stage}: retrying {len(bad)} failed games (round {attempt + 1})", flush=True)
            again = runner.run_jobs([(jobs[index][1], jobs[index][2]) for index in bad])
            for index, record in zip(bad, again):
                records[index] = record
        errors = [record for record in records if record.error]
        if errors:
            print(f"{stage}: dropping {len(errors)} failed games after retries", flush=True)
        results = {}
        unplayable = []
        for index, name in enumerate(docs):
            rows = [row for row in records[index * len(specs):(index + 1) * len(specs)] if not row.error]
            value = score_rows(rows, len(specs) - len(rows))
            if value is None:
                unplayable.append((index, name))
            else:
                results[name] = value
        for index, name in unplayable:
            if vectors is None:
                continue
            for attempt in range(6):
                vector = resample(optimizer._strategy)
                doc = space.decode(vector)
                if playable(doc):
                    break
            else:
                print(f"{stage}: {name} stayed unplayable after 6 resamples", flush=True)
                continue
            vectors[index] = vector
            docs[name] = doc
            rows = runner.run_jobs([(doc, spec) for spec in specs])
            records[index * len(specs):(index + 1) * len(specs)] = rows
            value = score_rows([row for row in rows if not row.error], 0)
            if value is None:
                continue
            results[name] = value
            results[name]["regenerated"] = attempt + 1
            print(f"{stage}: regenerated {name} after {attempt + 1} probe(s)", flush=True)
        if args.mixed_5v5 and len(results) < len(docs):
            atomic_json(out / f"failure-{stage}.json", {
                "expected": len(jobs), "valid": {name: value["games"] for name, value in results.items()},
                "errors": [record.to_json() for record in records if record.error][:8],
            })
            raise RuntimeError(f"{stage}: could not complete the full two-map panel for every candidate")
        if len(results) < len(docs):
            # Last resort: penalise whatever is still unusable so tell() gets its inputs.
            penalty = min((value["reward"] for value in results.values()), default=0.0) - 0.05
            for name in docs:
                if name not in results:
                    results[name] = {"reward": penalty, "by_map": {}, "games": 0, "dropped": len(specs),
                                     "wins": 0, "draws": 0, "losses": 0, "mean_wall_s": 0.0,
                                     "invalid": True}
            print(f"{stage}: penalised {sum(1 for value in results.values() if value.get('invalid'))} "
                  f"candidate(s) that could not be regenerated", flush=True)
        if not results or all(value.get("invalid") for value in results.values()):
            atomic_json(out / f"failure-{stage}.json",
                        {"games": len(records), "expected": len(jobs),
                         "errors": [record.to_json() for record in errors[:8]]})
            raise RuntimeError(f"{stage}: no playable candidate")
        completed += sum(value["games"] for value in results.values())
        atomic_json(out / "stages" / f"{stage}.json", results)
        print(f"{stage}: " + " ".join(f"{name}={value['reward']:.4f}" for name, value in results.items())
              + f"  [{time.monotonic() - started:.0f}s]", flush=True)
        return results

    checkpoint = out / "optimizer.pkl"
    if checkpoint.exists():
        optimizer = CmaEs.resume(checkpoint)
        if len(optimizer.mean) != space.dim:
            raise ValueError("optimizer checkpoint requires its original parameter space; start a new run from model weights")
        history = optimizer.resumed_state["history"]
        print(f"resume at generation {len(history)}", flush=True)
    else:
        optimizer = CmaEs(space, cfg.popsize, cfg.sigma0, cfg.seed, cfg.max_generations)
        history = []
    start_doc = baseline.doc

    def best_so_far():
        row = max(history, key=lambda entry: entry["fitness"])
        return row["winner"], read_json(out / "champions" / f"{row['stage']}.json")

    def contenders():
        docs = {"default": start_doc, "cma-mean": space.decode(optimizer.phenotype_mean)}
        if history:
            name, doc = best_so_far()
            docs[name] = doc
        return docs

    def evaluate(stage, generation):
        docs = contenders()
        result = panel(stage, docs, generation)
        ranked = sorted(((value["reward"], name) for name, value in result.items()), reverse=True)
        atomic_json(out / "evals" / f"{stage}.json",
                    {"ranking": [name for _, name in ranked], "results": result})
        atomic_json(out / "best_val.json", docs[ranked[0][1]])
        print(f"{stage} ranking: " + ", ".join(f"{name} {reward:.4f}" for reward, name in ranked), flush=True)
        return result

    if args.smoke:
        sample = space.decode(np.clip(space.encode() + np.random.default_rng(args.seed).normal(0, 0.1, space.dim), 0, 1))
        panel("smoke", {"default": start_doc, "sample": sample}, 900)
        return

    while len(history) < args.generations:
        generation = len(history) + 1
        atomic_json(out / "status.json", {"stage": f"gen-{generation:03d}", "generations": len(history),
                                          "target_generations": args.generations, "workers": cfg.n_workers,
                                          "updated_at": time.time()})
        # Pickle restores pycma's RandomState separately from numpy's process-global stream.
        np.random.seed(args.seed + generation)
        optimizer._strategy.sm.randn.__self__.seed(args.seed + generation)
        vectors = optimizer.ask()
        stage = f"gen-{generation:03d}"
        candidates = {f"{stage}-{index + 1:02d}": space.decode(vector)
                      for index, vector in enumerate(vectors)}
        started = time.monotonic()
        results = panel(stage, candidates, generation, vectors)
        elapsed = time.monotonic() - started
        scores = [results[name]["reward"] for name in candidates]
        optimizer.tell(vectors, [-score for score in scores])
        winner = max(candidates, key=lambda name: results[name]["reward"])
        atomic_json(out / "champions" / f"{stage}.json", candidates[winner])
        history.append({
            "stage": stage, "winner": winner, "fitness": results[winner]["reward"],
            "by_map": results[winner]["by_map"], "mean_fitness": statistics.fmean(scores),
            "sigma": optimizer.sigma, "elapsed_seconds": elapsed,
            "games": len(candidates) * games_per_map * len(entries),
            "mean_game_wall_seconds": statistics.fmean(value["mean_wall_s"] for value in results.values()),
        })
        atomic_pickle(checkpoint, {"es": optimizer._strategy, "history": history})
        atomic_json(out / "history.json", history)
        print(f"{stage}: winner {winner} reward {results[winner]['reward']:.4f} "
              f"(gen mean {statistics.fmean(scores):.4f}), sigma {optimizer.sigma:.4f}", flush=True)
        if args.snapshot_every and generation % args.snapshot_every == 0:
            snapshots = out / "checkpoints"
            snapshots.mkdir(parents=True, exist_ok=True)
            shutil.copy2(checkpoint, snapshots / f"optimizer-gen{generation:03d}.pkl")
            atomic_json(snapshots / f"cma-mean-gen{generation:03d}.json",
                        space.decode(optimizer.phenotype_mean))
            print(f"checkpoint gen{generation}", flush=True)
        if args.eval_every and generation % args.eval_every == 0:
            evaluate(f"eval-gen{generation:03d}", 5000 + generation)

    final = evaluate("final", 9000)
    ranked = sorted(((value["reward"], name) for name, value in final.items()), reverse=True)
    selected = ranked[0][1]
    if selected == "default":
        selected = max((name for name in final if name != "default"),
                       key=lambda name: final[name]["reward"])
    docs = contenders()
    atomic_json(out / "selected.json", docs[selected])
    atomic_json(out / "summary.json", {
        "selected": selected, "generations": len(history), "games": completed,
        "training_games": sum(row["games"] for row in history),
        "final": final, "ranking": [name for _, name in ranked],
        "popsize": args.popsize, "sigma0": args.sigma, "seed": args.seed,
        "panel": [entry.name for entry in entries], "games_per_map": games_per_map,
    })
    atomic_json(out / "status.json", {"stage": "complete", "generations": len(history),
                                      "workers": cfg.n_workers, "selected": selected,
                                      "updated_at": time.time()})
    print(f"complete: {len(history)} generations, {completed} games, selected {selected}", flush=True)


if __name__ == "__main__":
    main()
