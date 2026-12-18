"""Record one replay per selected (map, seed) with the chosen model.

The evaluation runner records nothing. This wraps ``rlkit.runner.Runner`` and flips
``record`` to true in the generated rollout spec, then copies the ``.replay`` and its
``<replay>.ai.json`` sidecar out of the per-game directory before the runner cleans it.

    python record_panel.py --model m.json --pool panel.json --picks picks.json \\
        --costs unit-costs.json --out rec --workers 8
"""

import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path

from rlkit.config import TrainConfig
from rlkit.match import MatchSpec, Matchup, candidate_seat
from rlkit.runner import Runner
from rlkit.util import read_json


class RecordingRunner(Runner):
    """Runner that asks the engine to record, and keeps the replay before cleanup."""

    def __init__(self, cfg: TrainConfig, run_dir: Path, keep: Path, tag: str = ""):
        super().__init__(cfg, run_dir)
        self.keep = keep
        self.tag = tag

    def _command(self, env, slots, spec, params_path, game_dir, spec_path):
        command = super()._command(env, slots, spec, params_path, game_dir, spec_path)
        # spec.json is written but the JVM has not been started yet: flip the record flag here.
        payload = Path(game_dir) / "spec.json"
        doc = json.loads(payload.read_text(encoding="utf-8"))
        doc["record"] = True
        payload.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        return command

    def capture_evidence(self, game_dir: Path, record) -> None:
        replays = sorted((game_dir / "replays").glob("*.replay")) if (game_dir / "replays").is_dir() else []
        if not replays:
            print(f"  no replay in {game_dir.name}", flush=True)
            return
        slug = re_slug(record.map)
        prefix = f"{self.tag}-" if self.tag else ""
        stem = f"{prefix}{slug}-{record.outcome}-s{record.seed}"
        self.keep.mkdir(parents=True, exist_ok=True)
        for source in replays:
            target = self.keep / f"{stem}.replay"
            shutil.copy2(source, target)
            sidecar = source.with_name(source.name + ".ai.json")
            if sidecar.is_file():
                shutil.copy2(sidecar, target.with_name(target.name + ".ai.json"))
        (self.keep / f"{stem}.result.json").write_text(
            json.dumps(record.to_json(), ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  kept {stem} {slug} {record.outcome} reward={record.reward:.3f} "
              f"ticks={record.ticks} wall={record.wall_s:.0f}s", flush=True)


def re_slug(name: str) -> str:
    keep = "".join(ch if ch.isalnum() or ch in " -_" else "" for ch in name)
    return " ".join(keep.split())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--picks", type=Path, required=True)
    parser.add_argument("--costs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--tag", default="", help="文件名前缀，用来区分不同模型")
    parser.add_argument("--max-ticks", type=int, default=337_500)
    parser.add_argument("--match-timeout", type=int, default=7200)
    args = parser.parse_args()

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    doc = read_json(args.model.resolve())
    picks = read_json(args.picks.resolve())
    panel = {}
    for item in (read_json(args.pool.resolve()) or {}).get("maps") or []:
        teams = tuple((int(t["spawn"]), str(t["ai"])) for t in item["teams"])
        spawns = [s for s, _ in teams]
        panel[item["name"]] = Matchup(item["name"], item["map"], (spawns[0], spawns[1]), teams)

    specs = []
    for name, pick in picks.items():
        if name not in panel:
            raise SystemExit(f"面板里没有这张图：{name}")
        entry = panel[name]
        seeds = pick if isinstance(pick, list) else [pick["seed"]]
        for k, seed in enumerate(seeds):
            spawn, slot = candidate_seat(entry, 0, k)
            specs.append(MatchSpec(entry, spawn, int(seed), k, candidate_slot=slot))
    print(f"recording {len(specs)} games with {args.workers} workers", flush=True)

    cfg = TrainConfig(params=args.model.resolve(), pool=args.pool.resolve(), out_dir=out.parent,
                      run_name=out.name, cost_table=args.costs.resolve(), n_workers=args.workers,
                      opponent_id="rwx.original.very-hard", seed=0, max_ticks=args.max_ticks,
                      match_timeout=args.match_timeout, retry_wall_limit=True, income=2.0,
                      scenario="hardupv4", popsize=1, sigma0=0.01, max_generations=1)
    runner = RecordingRunner(cfg, out, out / "kept", args.tag)
    started = time.monotonic()
    records = runner.games(doc, specs)
    print(f"done in {(time.monotonic() - started)/60:.1f} min: "
          f"{sum(1 for r in records if not r.error)} ok, {sum(1 for r in records if r.error)} failed",
          flush=True)
    for rec in records:
        if rec.error:
            print(f"  FAIL {rec.map}: {rec.error[:120]}", flush=True)


if __name__ == "__main__":
    main()
