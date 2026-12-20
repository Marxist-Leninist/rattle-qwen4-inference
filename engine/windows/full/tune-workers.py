#!/usr/bin/env python3
"""Tune worker count on the pinned O3 CPU executable, one run at a time."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import time

PE = "202bfeb97e8db72598e1fceb47c5a7bba8405d18b418cbe943dcc81dead1e50f"
SHARDS = ((9752076384, "83f6df72874c45d9340bb44a4de493a20484422035cb1c9b25cbf36d807a9a96"),
          (11520258240, "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4"))
TOKENS = (20, 13, 271, 40)
ORDER = (4, 6, 8, 8, 6, 4)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse(stdout):
    ids = tuple(map(int, re.findall(r"^next [0-9]+ ([0-9]+) ", stdout, re.M)))
    timing = re.findall(r"^done prompt=4 first_us=([0-9]+) decode_steps=3 "
                        r"decode_us=([0-9]+) packed_bytes=([0-9]+)$", stdout, re.M)
    if ids != TOKENS or len(timing) != 1:
        raise ValueError("Invalid full-model fixture or timing receipt")
    first, decode, packed = map(int, timing[0])
    if min(first, decode) <= 0 or packed != 11549484288:
        raise ValueError("Invalid or mismatched work")
    return dict(tokens=ids, first_seconds=first / 1e6,
                decode_tps=3e6 / decode, packed_bytes=packed)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("exe", type=Path)
    p.add_argument("shard1", type=Path)
    p.add_argument("shard2", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    if os.name != "nt":
        raise SystemExit("Native Windows only.")
    if args.exe.suffix.lower() != ".exe" or sha(args.exe) != PE:
        raise SystemExit("Wrong executable hash.")
    shards = (args.shard1, args.shard2)
    for path, (size, digest) in zip(shards, SHARDS):
        if path.stat().st_size != size or sha(path) != digest:
            raise SystemExit(f"Wrong checkpoint shard: {path.name}")
    args.out.mkdir(exist_ok=False)
    runner_env = {k: v for k, v in os.environ.items() if not k.upper().startswith("Q4_")}
    runner_env.update(Q4_BENCH="1", Q4_ARITHMETIC_PROFILE="ggml-cpu-59b7165-avx2-fma-diagnostic")
    results = []
    for index, n in enumerate(ORDER, 1):
        runner_env["Q4_THREADS"] = str(n)
        command = [str(args.exe.resolve()), *(str(s.resolve()) for s in shards),
                   "-", "4", "17", "10", "17", "28"]
        start = time.perf_counter()
        proc = subprocess.run(command, env=runner_env, capture_output=True, text=True,
                              errors="replace", creationflags=subprocess.CREATE_NO_WINDOW,
                              timeout=240)
        wall = time.perf_counter() - start
        (args.out / f"run-{index:02d}.out").write_text(proc.stdout, encoding="utf-8")
        (args.out / f"run-{index:02d}.err").write_text(proc.stderr, encoding="utf-8")
        proc.check_returncode()
        results.append(dict(workers=n, wall_seconds=wall, **parse(proc.stdout)))
        with (args.out / "runs.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(results[-1]) + chr(10))
    stats = {}
    for n in sorted(set(ORDER)):
        runs = [r for r in results if r["workers"] == n]
        stats[n] = {key: statistics.median(r[key] for r in runs)
                    for key in ("wall_seconds", "first_seconds", "decode_tps")}
    payload = json.dumps(dict(engine_sha256=PE, order=ORDER, medians=stats), indent=2)
    (args.out / "summary.json").write_text(payload + chr(10), encoding="utf-8")
    print(payload)


if __name__ == "__main__":
    main()
