"""Shard a fixed Hard-up schedule by mirrored pairs and merge validated results."""

import argparse
import os
import time
from collections import Counter, defaultdict
from pathlib import Path

import hardup_full_eval as full
from hardup_parity import JDK, existing, read, sha


TWO_VH = "team-8p-plus-2-very-hard"
THREE_VH = "team-8p-plus-3-very-hard"
GAMES_PER_ARM = 300
ARMS = {**full.ARMS, THREE_VH: ("large-team", 3)}
INPUTS = Path("input-tree/inputs")
WEIGHTS_SHA = "9837c88c1b9d3fb5528026b5aac3e723485d848ea8daf281d6e2e9da45789c57"


def pair_index(job):
    return int(job["id"].rsplit("-", 2)[1])


def select_shard(schedule, shard):
    return [job for job in schedule if (pair_index(job) % 5 == 0) == (shard == "local")]


def make_schedule(source):
    pairs = defaultdict(list)
    for job in source:
        team = job["group"].startswith("team-")
        label = (job["map_name"] + job["map"]).replace(" ", "").casefold()
        if team and ("环湖绝对平衡" in label or "valleypass" in label):
            continue
        pairs[job["group"], pair_index(job)].append(job)
    selected = set()
    for arm in full.ARMS:
        indices = sorted(index for group, index in pairs if group == arm)[:GAMES_PER_ARM // 2]
        if len(indices) != GAMES_PER_ARM // 2:
            raise ValueError(f"Insufficient eligible pairs in {arm}")
        for index in indices:
            pair = sorted(pairs[arm, index], key=lambda job: job["id"])
            if len(pair) != 2:
                raise ValueError(f"Missing mirrored game in {arm}/{index}")
            left, right = pair
            if ([left["id"][-1], right["id"][-1]] != ["0", "1"]
                    or any(left[key] != right[key] for key in ("map", "seed", "seats"))
                    or set(left["mine"]) != set(right["seats"]) - set(right["mine"])):
                raise ValueError(f"Invalid mirrored pair in {arm}/{index}")
            selected.update(job["id"] for job in pair)
    schedule = []
    for job in source:
        if job["id"] not in selected:
            continue
        schedule.append(job)
        if job["group"] == TWO_VH:
            remaining = sorted(set(job["seats"]) - set(job["mine"]) - set(job["very_hard"]))
            added = remaining[pair_index(job) % len(remaining)]
            schedule.append({**job, "group": THREE_VH,
                             "id": job["id"].replace(TWO_VH, THREE_VH, 1),
                             "very_hard": sorted([*job["very_hard"], added])})
    if len({job["id"] for job in schedule}) != len(schedule):
        raise ValueError("Duplicate schedule ID")
    for shard, count in (("local", 60), ("server", 240)):
        if Counter(job["group"] for job in select_shard(schedule, shard)) != dict.fromkeys(ARMS, count):
            raise ValueError(f"Unexpected counts in {shard} shard")
    return schedule


def prepare(out, prior):
    inputs = out / INPUTS
    source = prior / INPUTS / "schedule.json"
    old_manifest = read(prior / INPUTS / "manifest.json")
    if sha(source) != old_manifest["schedule_sha256"] or sha(inputs / full.CONFIG) != WEIGHTS_SHA:
        raise ValueError("The previous schedule or candidate differs from the frozen input")
    schedule = make_schedule(read(source))
    full.publish(inputs / "schedule.json", schedule)
    full.publish(inputs / "manifest.json", {
        **old_manifest,
        "weights_source": "hardupv4-cma21-continue100-20261127/inputs/cma-mean-21.json",
        "weights_sha256": WEIGHTS_SHA,
        "source_schedule_sha256": old_manifest["schedule_sha256"],
        "schedule_sha256": sha(inputs / "schedule.json"),
        "jdk": {name: sha(out / "runtime" / JDK / name) for name in ("bin/java", "lib/modules")},
        "counts": {"local": 360, "server": 1440},
    })


def part(out, shard, workers):
    full.ARMS = ARMS
    full.GAMES_PER_ARM = 60 if shard == "local" else 240
    started = time.monotonic()
    status = out / "status.json"
    inputs = out / INPUTS
    try:
        manifest = read(inputs / "manifest.json")
        for path, digest in {
            inputs / full.CONFIG: manifest["weights_sha256"],
            inputs / "schedule.json": manifest["schedule_sha256"],
            **{out / "input-tree" / name: digest for name, digest in manifest["maps"].items()},
            **{out / "runtime/lib" / name: digest for name, digest in manifest["jars"].items()},
            **{out / "runtime" / JDK / name: digest for name, digest in manifest["jdk"].items()},
        }.items():
            if sha(path) != digest:
                raise ValueError(f"Frozen input changed: {path}")
        schedule = read(inputs / "schedule.json")
        jobs = select_shard(schedule, shard)
        smoke = {}
        for job in schedule:
            key = job["group"]
            if key != THREE_VH or job["capacity"] == 10:
                smoke.setdefault((key, job["id"][-1] if key == THREE_VH else ""), job)
        full.publish(status, {"phase": "smoke", "planned": len(jobs), "valid": 0})
        print(f"{shard}: {len(jobs)} games, CPUs {sorted(os.sched_getaffinity(0))}", flush=True)
        args = argparse.Namespace(out=out)
        smoke_results = full.play(args, list(smoke.values()), workers, smoke=True)
        if len(smoke_results) != 7 or any(row["outcome"] != "draw" for row in smoke_results.values()):
            raise RuntimeError("Smoke validation failed")
        for _ in range(3):
            results = full.play(args, jobs, workers)
            valid = sum(results.get(job["id"], {}).get("outcome") in ("win", "draw", "loss") for job in jobs)
            if valid == len(jobs):
                full.publish(status, {"phase": "complete", "valid": valid, "planned": len(jobs),
                                      "elapsed_seconds": round(time.monotonic() - started, 1)})
                return
        raise RuntimeError(f"Only {valid}/{len(jobs)} valid games after retries")
    except Exception as error:
        full.publish(status, {**(read(status) if status.exists() else {}), "phase": "failed", "error": str(error)})
        raise


def checked_rows(path, schedule):
    accepted = {}
    jobs = {job["id"]: job for job in schedule}
    for row in existing(path):
        if row["outcome"] == "error":
            continue
        job = jobs.get(row["id"])
        if job is None or any(row.get(key) != value for key, value in job.items()):
            raise ValueError(f"Unexpected result in {path}: {row['id']}")
        if row["id"] in accepted:
            raise ValueError(f"Duplicate result: {row['id']}")
        accepted[row["id"]] = row
    if len(accepted) != len(jobs):
        raise ValueError(f"Incomplete result in {path}: {len(accepted)}/{len(jobs)}")
    return accepted


def half_draws(stats):
    total = stats["valid"]
    return (stats["wins"] + stats["draws"] / 2) / total if total else None


def merge(out, reference):
    full.ARMS = ARMS
    full.GAMES_PER_ARM = GAMES_PER_ARM
    schedule = read(out / "schedule.json")
    results = {}
    for shard in ("local", "server"):
        results.update(checked_rows(out / shard / "games.jsonl", select_shard(schedule, shard)))
    common = [job for job in schedule if job["group"] != THREE_VH]
    baseline = checked_rows(reference, common)
    summary = full.report(schedule, results)
    previous = full.report(common, baseline)
    for arm, stats in summary.items():
        stats["score_half_draws"] = half_draws(stats)
        if arm != THREE_VH:
            old = previous[arm]
            stats["gen100_matched"] = {**old, "score_half_draws": half_draws(old)}
            stats["score_delta_vs_gen100_pp"] = 100 * (stats["score_half_draws"] - half_draws(old))
    full.publish(out / "summary.json", {"overall": full.result_stats(list(results.values())), "arms": summary})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for name in ("prepare", "part", "merge"):
        mode = modes.add_parser(name)
        mode.add_argument("--out", type=Path, required=True)
        if name == "prepare":
            mode.add_argument("--prior", type=Path, required=True)
        if name == "part":
            mode.add_argument("--shard", choices=("local", "server"), required=True)
            mode.add_argument("--workers", type=int, required=True)
        if name == "merge":
            mode.add_argument("--reference", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args.out, args.prior)
    elif args.mode == "part":
        part(args.out, args.shard, args.workers)
    else:
        merge(args.out, args.reference)


if __name__ == "__main__":
    main()
