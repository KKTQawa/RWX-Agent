"""Verify a 2p model on a *fixed* CRN spec list drawn exactly like the training loop.

    python verify_2p.py --models base=a.json tuned=b.json --pool pool-2p.json \\
        --costs unit-costs.json --out verify --games 150 --workers 8
"""

import argparse
import json
import statistics
from pathlib import Path

from rlkit.config import TrainConfig
from rlkit.match import load_pool
from rlkit.runner import Runner
from rlkit.util import atomic_json, read_json

import random


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", required=True, help="name=path pairs")
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--costs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--games", type=int, default=150)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--seed", type=int, default=2026123001)
    parser.add_argument("--match-timeout", type=int, default=5400)
    args = parser.parse_args()

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    entries = load_pool(args.pool.resolve())
    # 与训练同一套抽样：按图等概率，1v1 席位逐局轮换
    from rlkit.match import make_specs
    specs = make_specs(entries, random.Random(args.seed), args.games, batch_size=6, phase=0)
    print(f"{len(entries)} maps, {len(specs)} fixed games (seed {args.seed})", flush=True)

    cfg = TrainConfig(params=Path(args.models[0].split("=", 1)[1]).resolve(),
                      pool=args.pool.resolve(), out_dir=out.parent, run_name=out.name,
                      cost_table=args.costs.resolve(), n_workers=args.workers,
                      opponent_id="rwx.original.very-hard", seed=args.seed,
                      max_ticks=337500, match_timeout=args.match_timeout,
                      retry_wall_limit=True, income=2.0, scenario="hardupv4")
    runner = Runner(cfg, out)
    summary = {}
    for pair in args.models:
        name, path = pair.split("=", 1)
        doc = read_json(Path(path).resolve())
        rows = [row for row in runner.run_jobs([(doc, spec) for spec in specs]) if not row.error]
        wins = sum(1 for row in rows if row.outcome == "win")
        draws = sum(1 for row in rows if row.outcome == "draw")
        losses = sum(1 for row in rows if row.outcome == "loss")
        summary[name] = {
            "games": len(rows), "wins": wins, "draws": draws, "losses": losses,
            "win_rate": wins / max(1, wins + losses),
            "win_rate_half_draws": (wins + draws / 2) / max(1, len(rows)),
            "mean_reward": statistics.fmean(row.reward for row in rows) if rows else None,
            "per_game": [{"map": row.map, "seed": row.seed, "outcome": row.outcome,
                          "reward": round(row.reward, 4), "wall": round(row.wall_s, 1)} for row in rows],
        }
        print(f"{name}: {wins}W/{draws}D/{losses}L ({len(rows)} games), "
              f"win {summary[name]['win_rate']*100:.1f}%, reward {summary[name]['mean_reward']:.3f}",
              flush=True)
    atomic_json(out / "verify.json", {"seed": args.seed, "specs": len(specs), "arms": summary})


if __name__ == "__main__":
    main()
