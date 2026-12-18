"""CMA-ES over the 2p map pool, branched from the gen200 model.

All model axes stay open. Each generation draws 36 candidates, every candidate plays
``--games-per-candidate`` games whose map/seating is drawn at random from the pool
(the two 8p/10p maps that the evaluation forces to a 1v1 are part of the pool).

    python evolve_v4_2p.py --params inputs/gen200.json --pool inputs/pool-2p.json \\
        --costs inputs/unit-costs.json --out out2p --workers 26 \\
        --popsize 36 --games-per-candidate 24 --generations 100
"""

import argparse
import dataclasses
import hashlib
import random
import statistics
import time
from pathlib import Path

import numpy as np

from rlkit.algorithm import CmaEs
from rlkit.config import TrainConfig
from rlkit.match import MatchSpec, make_specs, load_pool
from rlkit.params import ParamCodec
from rlkit.runner import Runner
from rlkit.util import atomic_json, atomic_pickle, read_json
from train_hardupv4 import NormalizedCodec


class PanelCodec(NormalizedCodec):
    """Normalized codec plus the cross-field invariants RwxOriginalAiTuning enforces."""

    def decode(self, vector):
        doc = super().decode(vector)
        reference = doc["reference"]
        credits = reference["attackCreditThresholds"]
        cap = reference["reclaimScoreCap"]["value"]
        low, high = credits["lowScore"], credits["highScore"]
        high_credits, low_credits = credits["highCredits"], credits["lowCredits"]
        if low["value"] > cap:
            low["value"] = round(max(low["min"], cap - 0.05), 2)
        if high["value"] >= low["value"]:
            high["value"] = round(max(high["min"], low["value"] - 0.05), 2)
        if high_credits["value"] <= low_credits["value"]:
            high_credits["value"] = round(min(high_credits["max"], low_credits["value"] + 50), 2)
        if high_credits["value"] <= low_credits["value"]:
            low_credits["value"] = round(max(low_credits["min"], high_credits["value"] - 50), 2)
        return doc


def candidate_specs(entries, seed, generation, index, games):
    """One candidate's games: maps drawn at random, seats alternating on 1v1 entries."""
    rng = random.Random(seed * 7919 + generation * 104729 + index * 1299709)
    return make_specs(entries, rng, games, batch_size=6, phase=generation + index)


def validation_specs(entries, games_per_map):
    """Fixed spec set for the periodic comparison (same seeds for every checkpoint)."""
    specs = []
    for index, entry in enumerate(entries):
        for repeat in range(games_per_map):
            specs.append(MatchSpec(entry, entry.pair[0], 8_100_000 + index * 100 + repeat, repeat,
                                   candidate_slot=0))
    return specs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--params", type=Path, required=True, help="start model (gen200)")
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--costs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(4, 33), default=26)
    parser.add_argument("--popsize", type=int, default=36)
    parser.add_argument("--sigma", type=float, default=0.06)
    parser.add_argument("--generations", type=int, choices=range(3, 301), default=100)
    parser.add_argument("--games-per-candidate", type=int, default=24)
    parser.add_argument("--eval-every", type=int, default=10)
    parser.add_argument("--eval-games-per-map", type=int, default=4)
    parser.add_argument("--snapshot-every", type=int, default=10)
    parser.add_argument("--match-timeout", type=int, default=5400)
    parser.add_argument("--seed", type=int, default=2026121901)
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
    if space.dim not in (123, 125):
        raise ValueError(f"start model must open all 123 or 125 axes, got {space.dim}")
    if space.decode(space.encode()) != baseline.doc:
        raise ValueError("start model does not round-trip through the training codec")
    entries = load_pool(cfg.pool)
    maps = [entry.name for entry in entries]
    games = 2 if args.smoke else args.games_per_candidate
    epe = 1 if args.smoke else args.eval_games_per_map
    inputs = (cfg.params, cfg.pool, cfg.cost_table, *(Path(entry.map) for entry in entries))
    missing = [entry.map for entry in entries if not (out.parent / entry.map).is_file()]
    if missing:
        raise FileNotFoundError("\n".join(missing))
    atomic_json(out / "inputs.json", {
        "config": cfg.to_json(), "active_axis_count": len(baseline.active),
        "games_per_candidate": games, "panel": [{"name": e.name, "map": e.map} for e in entries],
        "sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs},
    })
    print(f"pool: {len(entries)} entries; {args.popsize} candidates x {games} games = "
          f"{args.popsize * games} games/generation", flush=True)

    runner = Runner(cfg, out)
    probe_cfg = dataclasses.replace(cfg, max_ticks=120, match_timeout=300, n_workers=1)
    probe_runner = Runner(probe_cfg, out / "probe")
    probe_spec = MatchSpec(min(entries, key=lambda e: len(e.teams or ())), 1, 11, 0, candidate_slot=0)
    completed = 0

    def playable(doc):
        return not probe_runner.run_jobs([(doc, probe_spec)])[0].error

    def resample(strategy):
        z = np.random.standard_normal(strategy.N)
        x = strategy.mean + strategy.sigma * (strategy.B @ (strategy.D * z))
        return strategy.gp.pheno(x, into_bounds=strategy.boundary_handler.repair)

    def summary_of(rows, dropped):
        valid = [row for row in rows if not row.error]
        if len(valid) < min(6, max(2, games // 4)):
            return None
        outcomes = [row.outcome for row in valid]
        return {
            "reward": statistics.fmean(row.reward for row in valid),
            "games": len(valid), "dropped": dropped,
            "wins": outcomes.count("win"), "draws": outcomes.count("draw"),
            "losses": outcomes.count("loss"),
            "mean_wall_s": statistics.fmean(row.wall_s for row in valid),
        }

    def run_generation(stage, docs, generation, vectors=None):
        nonlocal completed
        spec_sets = {name: candidate_specs(entries, args.seed, generation, index, games)
                     for index, name in enumerate(docs)}
        jobs = [(name, doc, spec) for name, doc in docs.items() for spec in spec_sets[name]]
        started = time.monotonic()
        records = runner.run_jobs([(doc, spec) for _, doc, spec in jobs])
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
            print(f"{stage}: {len(errors)} failed games; first:", flush=True)
            for record in errors[:4]:
                print(f"  {record.map} seed {record.seed}: {record.error[:160]}", flush=True)
        results, unplayable = {}, []
        for index, name in enumerate(docs):
            span = len(spec_sets[name])
            rows = records[index * span:(index + 1) * span]
            value = summary_of(rows, span - sum(1 for row in rows if not row.error))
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
            rows = runner.run_jobs([(doc, spec) for spec in spec_sets[name]])
            value = summary_of(rows, 0)
            if value is None:
                continue
            results[name] = value
            results[name]["regenerated"] = attempt + 1
            print(f"{stage}: regenerated {name} after {attempt + 1} probe(s)", flush=True)
        if len(results) < len(docs):
            penalty = min((value["reward"] for value in results.values()), default=0.0) - 0.05
            for name in docs:
                if name not in results:
                    results[name] = {"reward": penalty, "games": 0, "dropped": len(spec_sets[name]),
                                     "wins": 0, "draws": 0, "losses": 0, "mean_wall_s": 0.0,
                                     "invalid": True}
        completed += sum(value["games"] for value in results.values())
        atomic_json(out / "stages" / f"{stage}.json", results)
        print(f"{stage}: best {max(value['reward'] for value in results.values()):.4f} "
              f"median {statistics.median(value['reward'] for value in results.values()):.4f}"
              f"  [{time.monotonic() - started:.0f}s]", flush=True)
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

    fixed = validation_specs(entries, epe)

    def evaluate(stage):
        docs = contenders()
        jobs = [(name, doc, spec) for name, doc in docs.items() for spec in fixed]
        records = runner.run_jobs([(doc, spec) for _, doc, spec in jobs])
        result = {}
        for index, name in enumerate(docs):
            span = len(fixed)
            value = summary_of(records[index * span:(index + 1) * span], 0)
            if value:
                result[name] = value
        ranked = sorted(((value["reward"], name) for name, value in result.items()), reverse=True)
        atomic_json(out / "evals" / f"{stage}.json",
                    {"ranking": [name for _, name in ranked], "results": result})
        atomic_json(out / "best_val.json", docs[ranked[0][1]])
        print(f"{stage} ranking: " + ", ".join(f"{name} {reward:.4f}" for reward, name in ranked),
              flush=True)
        return result

    if args.smoke:
        sample = space.decode(np.clip(space.encode() + np.random.default_rng(args.seed).normal(0, 0.1, space.dim), 0, 1))
        run_generation("smoke", {"default": start_doc, "sample": sample}, 900)
        return

    while len(history) < args.generations:
        generation = len(history) + 1
        np.random.seed(args.seed + generation)
        optimizer._strategy.sm.randn.__self__.seed(args.seed + generation)
        vectors = optimizer.ask()
        stage = f"gen-{generation:03d}"
        candidates = {f"{stage}-{index + 1:02d}": space.decode(vector)
                      for index, vector in enumerate(vectors)}
        started = time.monotonic()
        results = run_generation(stage, candidates, generation, vectors)
        elapsed = time.monotonic() - started
        scores = [results[name]["reward"] for name in candidates]
        optimizer.tell(vectors, [-score for score in scores])
        winner = max(candidates, key=lambda name: results[name]["reward"])
        (out / "champions").mkdir(exist_ok=True)
        atomic_json(out / "champions" / f"{stage}.json", candidates[winner])
        history.append({
            "stage": stage, "winner": winner, "fitness": results[winner]["reward"],
            "mean_fitness": statistics.fmean(scores), "sigma": optimizer.sigma,
            "elapsed_seconds": elapsed, "games": sum(value["games"] for value in results.values()),
            "mean_game_wall_seconds": statistics.fmean(value["mean_wall_s"] for value in results.values()),
        })
        atomic_pickle(checkpoint, {"es": optimizer._strategy, "history": history})
        atomic_json(out / "history.json", history)
        print(f"{stage}: winner {winner} reward {results[winner]['reward']:.4f} "
              f"(gen mean {statistics.fmean(scores):.4f}), sigma {optimizer.sigma:.4f}", flush=True)
        if args.snapshot_every and generation % args.snapshot_every == 0:
            snapshots = out / "checkpoints"
            snapshots.mkdir(parents=True, exist_ok=True)
            import shutil
            shutil.copy2(checkpoint, snapshots / f"optimizer-gen{generation:03d}.pkl")
            atomic_json(snapshots / f"cma-mean-gen{generation:03d}.json",
                        space.decode(optimizer.phenotype_mean))
            print(f"checkpoint gen{generation}", flush=True)
        if args.eval_every and generation % args.eval_every == 0:
            evaluate(f"eval-gen{generation:03d}")

    final = evaluate("final")
    ranked = sorted(((value["reward"], name) for name, value in final.items()), reverse=True)
    selected = ranked[0][1]
    if selected == "default":
        selected = max((name for name in final if name != "default"),
                       key=lambda name: final[name]["reward"])
    docs = contenders()
    atomic_json(out / "selected.json", docs[selected])
    atomic_json(out / "summary.json", {
        "selected": selected, "generations": len(history), "games": completed,
        "final": final, "ranking": [name for _, name in ranked],
        "popsize": args.popsize, "sigma0": args.sigma, "seed": args.seed,
        "games_per_candidate": games, "panel": maps,
    })
    atomic_json(out / "status.json", {"stage": "complete", "generations": len(history),
                                      "workers": cfg.n_workers, "selected": selected,
                                      "updated_at": time.time()})
    print(f"complete: {len(history)} generations, {completed} games, selected {selected}", flush=True)


if __name__ == "__main__":
    main()
