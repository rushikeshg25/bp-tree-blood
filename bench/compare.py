"""Compare three native builds on Linux x86-64. CSV goes to stdout."""
import argparse
import csv
import hashlib
import itertools
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from bisect import bisect_left
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "bench/original"
PACKED = ROOT / "bench/packed"
# rushikeshg25/bp-tree lib.go, merged in PR #3.
GO_REVISION = "b51ab66cda1f8074f9c0831e2dce9f21eb47b5a2"
GO_SHA256 = "24ff80ee79aa2a385af9054232171ef299feb3462fb414a6a903a5147c92d0b6"
ENV = dict(os.environ, GOAMD64="v3", GOMAXPROCS="1", BLOOD_CPU="x86-64-v3")


def run(*cmd, cwd=ROOT):
    return subprocess.check_output(cmd, cwd=cwd, env=ENV)


def reference():
    """Compute the expected checksums without a B+ tree."""
    def checksum(values):
        result = 0
        for key in sorted(values):
            result = (result * 31 + key + 100001) % 1000000007
        return result

    keys = []
    state = 42
    for _ in range(400000):
        state = state * 48271 % 2147483647
        keys.append(state % 200000 - 100000)

    ordered = sorted(keys[:100000])
    present = set(ordered)
    total = 0
    for key in keys[100000:150000]:
        start = bisect_left(ordered, key)
        end = bisect_left(ordered, key + 64)
        total += sum(value + 100001 for value in ordered[start:end])
    return {
        "insert": checksum(ordered),
        "search": sum(i + 1 for i, k in enumerate(keys[100000:]) if k in present),
        "range": total,
        "delete": checksum(keys[128:4096]),
    }


def build(tmp):
    if hashlib.sha256((PACKED / "packed.go").read_bytes()).hexdigest() != GO_SHA256:
        raise ValueError(f"bench/packed/packed.go differs from bp-tree {GO_REVISION} lib.go")
    print(f"go-packed: bp-tree {GO_REVISION}", file=sys.stderr)
    for cmd in [("go", "version"), ("blood", "--version"), ("clang", "--version")]:
        print(run(*cmd).decode().splitlines()[0], file=sys.stderr)

    go = ["go", "build", "-ldflags=-s -w"]
    blood = ["blood", "build", "--release", "--opt", "3"]
    run(*go, "-o", tmp / "go-demo", ".", cwd=ORIGINAL)
    run(*blood, "-o", tmp / "blood-demo")
    if run(tmp / "go-demo") != run(tmp / "blood-demo"):
        raise ValueError("Demo output differs")
    for name in ["go-demo", "blood-demo"]:
        print(name, (tmp / name).stat().st_size, "bytes", file=sys.stderr)

    # Go requires explicitly listed files to share a directory.
    for src in [ORIGINAL / "lib.go", ORIGINAL / "model_test.go",
                PACKED / "main.go", PACKED / "packed.go"]:
        shutil.copyfile(src, tmp / src.name)
    run("go", "test", "packed.go", "model_test.go", cwd=tmp)
    run(*go, "-o", "go-original", "main.go", "lib.go", cwd=tmp)
    run(*go, "-o", "go-packed", "main.go", "packed.go", cwd=tmp)
    run(*blood, "bptree.benchmark.main", "-o", tmp / "blood")


def measure(tmp, name, cpu, expected):
    rss = tmp / "rss"
    start = time.perf_counter_ns()
    output = run("taskset", "-c", str(cpu), "/usr/bin/time", "-f", "%M",
                 "-o", rss, tmp / name)
    wall = time.perf_counter_ns() - start
    times = {}
    checksums = {}
    for line in output.decode().splitlines():
        op, ns, digest = line.split()
        times[op] = int(ns)
        checksums[op] = int(digest)
    if checksums != expected or min(times.values()) <= 0:
        raise ValueError(f"{name} returned invalid measurements: {output!r}")
    return {**times, "wall": wall, "peak_kib": int(rss.read_text())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--rounds", type=int, default=12)
    args = parser.parse_args()
    if args.rounds < 6 or args.rounds % 6:
        parser.error("Use a positive multiple of six to balance all run orders.")
    if args.cpu not in os.sched_getaffinity(0):
        parser.error("Choose a CPU available to this process.")
    names = ("go-original", "go-packed", "blood")
    expected = reference()
    print(f"CPU {args.cpu}, checksums {expected}", file=sys.stderr)
    records = {name: [] for name in names}
    with tempfile.TemporaryDirectory(prefix="bp-tree-") as directory:
        tmp = Path(directory)
        build(tmp)
        for name in names:
            measure(tmp, name, args.cpu, expected)

        orders = list(itertools.permutations(names))
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["round", "position", "build", "insert_ns", "search_ns",
                         "range_ns", "delete_ns", "wall_ns", "peak_kib"])
        for index in range(args.rounds):
            for pos, name in enumerate(orders[index % len(orders)], 1):
                row = measure(tmp, name, args.cpu, expected)
                writer.writerow([index + 1, pos, name, *row.values()])
                records[name].append(row)
            sys.stdout.flush()
            print(f"Round {index + 1}/{args.rounds}", file=sys.stderr)

    print("Medians in ms and MiB", file=sys.stderr)
    for name, rows in records.items():
        medians = {k: round(statistics.median(r[k] for r in rows) /
                            (1024 if k == "peak_kib" else 1e6), 2) for k in rows[0]}
        print(name, medians, file=sys.stderr)


if __name__ == "__main__":
    main()
