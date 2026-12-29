# B+ tree in Blood

A standalone port of [rushikeshg25/bp-tree](https://github.com/rushikeshg25/bp-tree/tree/a848e57376d4a61123a51990403e18c952166378). It stores signed 64-bit integers in memory, keeps duplicates, and supports insert, search, inclusive range scans and single-occurrence deletion.

<p align="center">
  <a href="#measurements"><img src="docs/runtime.svg" width="100%" alt="Median wall time over 12 rounds. Original Go took 1,015 ms, optimized Go 508 ms and Blood 381 ms."></a>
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

Blood took **62.5% less time than original Go** and **25.0% less time than optimized Go** for the full workload. Changing the Go implementation alone halved its runtime.

The [original Go tree](bench/original/lib.go) links separately allocated nodes with pointers. [Optimized Go](bench/packed/packed.go) and [Blood](tree.blood) store nodes in one contiguous array and link them by index. Both use fixed-size arrays for keys and children and traverse the tree iteratively. Comparing these two versions helps separate the effects of the data layout from the choice of language.

### Execution time

Each time is the median of 12 runs on one Linux laptop. The last two columns show the speed ratio (Go time divided by Blood time) and how much less or more time Blood took. All calculations use the unrounded [raw samples](bench/results.csv). Optimized Go appears as `go-packed` in the CSV.

| Workload | Original Go | Optimized Go | Blood | Blood vs original | Blood vs optimized |
| --- | ---: | ---: | ---: | ---: | ---: |
| 100,000 inserts | 103.77 ms | 66.15 ms | **44.46 ms** | 2.33×<br>57.2% less | 1.49×<br>32.8% less |
| 300,000 point searches | 269.94 ms | **152.43 ms** | 157.78 ms | 1.71×<br>41.6% less | 0.97×<br>3.5% more |
| 50,000 range scans | 210.61 ms | 103.66 ms | **90.31 ms** | 2.33×<br>57.1% less | 1.15×<br>12.9% less |
| 128 successful deletes | 399.46 ms | 148.44 ms | **78.26 ms** | 5.10×<br>80.4% less | 1.90×<br>47.3% less |
| **Whole process** | 1,015.16 ms | 507.54 ms | **380.70 ms** | **2.67×**<br>62.5% less | **1.33×**<br>25.0% less |

- **Point searches were close.** Optimized Go had the lower median, though Blood won 7 of 12 rounds.
- **Deletes showed the biggest gain.** All three versions rebuild the tree after each successful delete. Counting only inserts, searches and scans, the median sum per run was 582.35 ms in original Go, 322.41 ms in optimized Go and 285.52 ms in Blood. That reduces Blood’s advantage over optimized Go to 11.4%.
- **Full runs varied.** Blood finished first in 11 rounds and beat original Go in all 12. The middle 50% of wall times spanned 857–1,258 ms for original Go, 423–549 ms for optimized Go and 343–431 ms for Blood.

Wall time includes process startup, timing wrappers, input generation, validation inside the executable and shutdown. Each row has its own median, so the phase times do not add up to the whole-process median. The runner excludes one warm-up process per build.

### Memory and executable size

| Metric | Original Go | Optimized Go | Blood | Reduction vs original Go | Reduction vs optimized Go |
| --- | ---: | ---: | ---: | ---: | ---: |
| Median peak resident memory | 38.14 MiB | 33.76 MiB | **11.92 MiB** | 68.7% | 64.7% |
| Stripped demo executable | 1,488.16 KiB | No demo | **214.34 KiB** | 85.6% | N/A |

Peak resident memory covers the entire benchmark process. The size comparison uses the two demos that produce identical output. The Go demo links statically (1,523,872 bytes). The Blood demo links dynamically (219,480 bytes), so shared libraries are outside its file size. Optimized Go only has a benchmark driver.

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

The recorded run used Linux x86-64, an Intel Core i7-1370P, logical CPU 4, Go 1.27.5, Blood 0.0.26 and Clang 18.1.3. The [runner](bench/compare.py) needs Python 3, GNU time at `/usr/bin/time`, `taskset` and an x86-64-v3 CPU. Omit `--cpu 4` to use the first available CPU.

```sh
blood test --release
blood lint
(cd bench/original && go test -race ./...)
python3 bench/compare.py --cpu 4 > /tmp/bp-tree-results.csv
```

- The [original Go files](bench/original) come from commit [a848e57](https://github.com/rushikeshg25/bp-tree/commit/a848e57376d4a61123a51990403e18c952166378). Both Go trees run the [same driver](bench/packed/main.go). Go builds use `GOAMD64=v3`, `GOMAXPROCS=1` and `-ldflags="-s -w"`. Blood uses `BLOOD_CPU=x86-64-v3` and `--release --opt 3`.
- The [Blood driver](bench/benchmark.blood) and Go driver generate the same keys in the interval −100,000 through 99,999, starting with seed 42. Each range spans 64 integer values. The delete phase starts with a separate 4,096-key tree. The runner cycles through all six build orders twice, pins each process to one CPU, and excludes compilation from the measurements.
- The runner compares demo output byte for byte, runs the original multiset tests against optimized Go, and checks every process against an independent Python model. The [Blood tests](tree_test.blood) also check 1,500 mixed updates, split duplicates, extreme integers, range ownership and reuse after deletion.

## What Blood offers here

Blood checks ownership at compile time and produces native code without a garbage collector. In this port, the tree owns all nodes and each range result owns its storage. Only printing requires an I/O service. The compiler, test runner, linter and sanitizers share a single CLI.

These results cover one fixed workload on a shared laptop. Compiler optimizations, allocator behavior, growth policies and runtime costs all contribute. The benchmark cannot attribute the difference to garbage collection alone. [Blood is pre-alpha](https://github.com/anomalyco/blood#readme), with known gaps in ownership checking and no compatibility guarantee before 1.0. Keep the compiler version pinned for repeatable experiments.
