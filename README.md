# B+ tree in Blood

A standalone port of [rushikeshg25/bp-tree](https://github.com/rushikeshg25/bp-tree/tree/a848e57376d4a61123a51990403e18c952166378). It stores signed 64-bit integers in memory, keeps duplicates, and supports insert, search, inclusive range scans and single-occurrence deletion.

<p align="center">
  <a href="#measurements"><img src="docs/runtime.svg" width="100%" alt="Median wall time over 12 rounds. Original Go took 817 ms, optimized Go from PR #3 took 370 ms and Blood took 314 ms."></a>
</p>

<p align="center">
  <a href="package.blood"><img src="https://img.shields.io/badge/Blood-0.0.26-b32e42" alt="Blood 0.0.26"></a>
  <a href="#reproduce-the-benchmark"><img src="https://img.shields.io/badge/Go-1.27.5-086b80" alt="Go 1.27.5"></a>
  <a href="bench/results.csv"><img src="https://img.shields.io/badge/Measurements-36_runs-276447" alt="36 measured runs"></a>
</p>

<p align="center">
  <a href="#measurements">Measurements</a> ·
  <a href="#run-the-demo">Run the demo</a> ·
  <a href="#reproduce-the-benchmark">Reproduce the benchmark</a> ·
  <a href="bench/results.csv">Raw samples</a>
</p>

## Measurements

Blood completed the workload in **314.11 ms** versus **369.57 ms** for the optimized Go tree merged in [bp-tree PR #3](https://github.com/rushikeshg25/bp-tree/pull/3). That’s **15.0% less wall time** and **64.2% less peak memory**. Go had a small lead on point searches.

The [original Go tree](https://github.com/rushikeshg25/bp-tree/blob/a848e57376d4a61123a51990403e18c952166378/lib.go) links individually allocated nodes with pointers. [Optimized Go](https://github.com/rushikeshg25/bp-tree/blob/b51ab66cda1f8074f9c0831e2dce9f21eb47b5a2/lib.go) and [Blood](tree.blood) use a contiguous array of nodes, fixed-size key and child arrays, and iterative traversal. The Go changes alone reduced wall time by **54.8%**.

### Execution time

Each time is the median of 12 runs on one Linux laptop. The last two columns show the ratio of Go time to Blood time and the percentage change in time for Blood. All calculations use the unrounded [raw samples](bench/results.csv).

| Workload | Original Go | Optimized Go | Blood | Blood vs original | Blood vs optimized |
| --- | ---: | ---: | ---: | ---: | ---: |
| 100,000 inserts | 84.56 ms | 54.16 ms | **37.12 ms** | 2.28×<br>56.1% less | 1.46×<br>31.5% less |
| 300,000 point searches | 219.83 ms | **123.67 ms** | 126.94 ms | 1.73×<br>42.3% less | 0.97×<br>2.6% more |
| 50,000 range scans | 169.13 ms | 83.13 ms | **68.67 ms** | 2.46×<br>59.4% less | 1.21×<br>17.4% less |
| 128 successful deletes | 326.26 ms | 92.96 ms | **66.83 ms** | 4.88×<br>79.5% less | 1.39×<br>28.1% less |
| **Whole process** | 817.18 ms | 369.57 ms | **314.11 ms** | 2.60×<br>61.6% less | 1.18×<br>15.0% less |

- **Overall.** Blood finished first in all 12 rounds. The middle 50% of wall times spanned 813–826 ms for original Go, 367–371 ms for optimized Go and 312–317 ms for Blood.
- **Point searches.** Optimized Go won 9 of 12 rounds. It took 3.27 ms less than Blood at the median across 300,000 searches.
- **Deletes.** All three trees rebuild after a successful delete. Merged Go reserves space for the previous node count. Blood starts with a fresh tree. Summing only inserts, searches and scans within each run, the medians were 473.88 ms for original Go, 261.53 ms for optimized Go and 233.68 ms for Blood.

Wall time includes startup, timing wrappers, input generation, validation inside the executable and shutdown. Each row has its own median, so the phase times do not add up to the whole-process median. The runner excludes one warm-up process per build.

### Memory and executable size

| Metric | Original Go | Optimized Go | Blood | Reduction vs original Go | Reduction vs optimized Go |
| --- | ---: | ---: | ---: | ---: | ---: |
| Median peak resident memory | 34.46 MiB | 33.68 MiB | **12.05 MiB** | 65.0% | 64.2% |
| Stripped demo executable | 1,488.16 KiB | 1,488.16 KiB | **214.34 KiB** | 85.6% | 85.6% |

Peak resident memory covers the entire benchmark process. The demos produced identical output. Both Go binaries linked statically (1,523,872 bytes each). The Blood binary linked dynamically (219,480 bytes), so its file size excludes shared libraries.

## Run the demo

Install [Blood 0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26) and a compatible Clang. The package uses only Blood's standard library. Run these commands in the repository root.

```sh
blood check
blood test
blood run
```

The [demo](main.blood) prints the tree after each insertion. It then finds 15 and 45 and reports that 10 is missing. This smaller example shows how the API handles duplicates.

```blood
test "delete one copy" {
    let tree = BPlusTree.new()
    tree.insert(3)
    tree.insert(3)
    tree.insert(7)
    assert tree.search(3)
    assert tree.range(3, 7).len() == 3
    assert tree.delete(3)
    assert tree.range(3, 3).len() == 1
}
```

[The tree](tree.blood) owns a vector of nodes with up to three keys and four child indices each. The indices remain valid when the vector grows. A search follows equal separators to the right. A range scan follows them to the left, then walks linked leaves to include every copy of the lower bound. It returns an independent vector. Inverted bounds produce an empty result.

As in the Go project, a successful delete rebuilds the tree from the remaining sorted keys. It costs O(n log n). Missing deletes scan the leaves and return false. The tree is single-threaded and has no persistent storage.

## Reproduce the benchmark

The [36 samples](bench/results.csv) identify the original Go tree as [`go-a848e57`](https://github.com/rushikeshg25/bp-tree/commit/a848e57376d4a61123a51990403e18c952166378), the merged tree as [`go-b51ab66`](https://github.com/rushikeshg25/bp-tree/commit/b51ab66cda1f8074f9c0831e2dce9f21eb47b5a2), and the Blood port as [`blood-953870e`](https://github.com/rushikeshg25/bp-tree-blood/commit/953870eb12862d51f66086fd9ebfe47e41b1ebcf). The [earlier results](https://github.com/rushikeshg25/bp-tree-blood/blob/953870eb12862d51f66086fd9ebfe47e41b1ebcf/bench/results.csv) used the [Go prototype](bench/packed/packed.go).

The recorded run used Linux x86-64, an Intel Core i7-1370P, logical CPU 4, Go 1.27.5, Blood 0.0.26 and Clang 18.1.3. The [runner](bench/compare.py) needs Python 3, GNU time at `/usr/bin/time`, `taskset` and an x86-64-v3 CPU. Omit `--cpu 4` to use the first available CPU.

The runner uses the prototype by default. Run these commands from the repository root to download and verify the merged Go source in a temporary copy. This step requires Git, tar and curl. In the new CSV, `go-original` is the original Go tree, `go-packed` is merged Go and `blood` is the port. The last line prints the CSV path.

```sh
(
  set -e
  work=$(mktemp -d)
  git archive HEAD | tar -x -C "$work"
  curl -q -fsSL https://raw.githubusercontent.com/rushikeshg25/bp-tree/b51ab66cda1f8074f9c0831e2dce9f21eb47b5a2/lib.go \
    -o "$work/bench/packed/packed.go"
  test "$(git hash-object "$work/bench/packed/packed.go")" = 389b5fb0550803b203f91169531ac936bb3995db
  cd "$work"
  export GOFLAGS=-buildvcs=false
  blood test --release
  blood lint
  (cd bench/original && go test -race ./...)
  python3 bench/compare.py --cpu 4 > results.csv
  echo "$work/results.csv"
)
```

- The [original Go files](bench/original) come from commit [a848e57](https://github.com/rushikeshg25/bp-tree/commit/a848e57376d4a61123a51990403e18c952166378). Both Go trees run the [same driver](bench/packed/main.go). Go builds use `GOAMD64=v3`, `GOMAXPROCS=1` and `-ldflags="-s -w"`. Blood uses `BLOOD_CPU=x86-64-v3` and `--release --opt 3`.
- The [Blood driver](bench/benchmark.blood) and Go driver generate the same keys in the interval −100,000 through 99,999, starting with seed 42. Each range spans 64 integer values. The delete phase starts with a separate 4,096-key tree. The runner cycles through all six build orders twice, pins each process to one CPU, and excludes compilation from the measurements.
- The runner compares demo output byte for byte, runs the original multiset tests against optimized Go, and checks every process against an independent Python model. The [Blood tests](tree_test.blood) also check 1,500 mixed updates, split duplicates, extreme integers, range ownership and reuse after deletion.

## What Blood offers here

Blood checks ownership at compile time and produces native code without a garbage collector. In this port, the tree owns all nodes and each range result owns its storage. Only printing requires an I/O service. The compiler, test runner, linter and sanitizers share a single CLI.

These results cover one fixed workload on a shared laptop. Compiler optimizations, allocator behavior, growth policies and runtime costs all contribute. The benchmark cannot attribute the difference to garbage collection alone. [Blood is pre-alpha](https://github.com/anomalyco/blood#readme), with known gaps in ownership checking and no compatibility guarantee before 1.0. Keep the compiler version pinned for repeatable experiments.
