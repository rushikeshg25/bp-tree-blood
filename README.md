# B+ tree in Blood

A standalone port of [rushikeshg25/bp-tree](https://github.com/rushikeshg25/bp-tree/tree/a848e57376d4a61123a51990403e18c952166378). It stores signed 64-bit integers in memory, keeps duplicates, and supports insert, search, inclusive range scans and single-occurrence deletion.

On one Linux laptop the full benchmark took **381 ms in Blood**, **1,015 ms in the original Go implementation** and **508 ms in Go with the same node layout as Blood**. The layout change alone accounted for much of the improvement. See the [measurements](#measurements) and [raw samples](bench/results.csv).

## Run the demo

Install [Blood 0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26) and a compatible Clang. The package uses only Blood's standard library. Run these commands in the repository root.

```sh
blood check
blood test
blood run
```

The [demo](main.blood) prints the tree after each insertion and then searches for three keys. This smaller example shows how the API handles duplicates.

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

## Measurements

Medians across 12 fresh processes per build, with one unreported warm-up per build. Each row uses its own median. Shorter times and smaller peak memory are better.

| Workload | Original Go | Indexed Go | Blood | Blood time saved vs original |
| --- | ---: | ---: | ---: | ---: |
| 100,000 inserts | 103.77 ms | 66.15 ms | 44.46 ms | 57.2% |
| 300,000 point searches | 269.94 ms | 152.43 ms | 157.78 ms | 41.6% |
| 50,000 range scans | 210.61 ms | 103.66 ms | 90.31 ms | 57.1% |
| 128 successful deletes | 399.46 ms | 148.44 ms | 78.26 ms | 80.4% |
| **Whole process** | **1,015.16 ms** | **507.54 ms** | **380.70 ms** | **62.5%** |
| Peak resident memory | 38.14 MiB | 33.76 MiB | 11.92 MiB | — |

Blood finished ahead of original Go in 12 of 12 rounds and ahead of indexed Go in 11 of 12 rounds. The middle 50% of wall times spanned 857–1,258 ms for original Go, 423–549 ms for indexed Go and 343–431 ms for Blood. These timings include process startup, the timing wrappers, input generation, validation work inside the executable, and shutdown. Peak resident memory covers the whole executable.

The [indexed Go control](bench/packed/packed.go) uses fixed arrays, a contiguous node store and iterative descent like Blood. Against this control, Blood used **25.0% less wall time** and **64.7% less peak memory**. The point-search medians slightly favored Go, but the two builds traded places across runs. The strongest improvement came from rebuilding trees on deletion. Summing just inserts, lookups and scans per run, Blood took 11.4% less time than indexed Go at the median. A lookup-heavy application could see a much smaller gain.

The stripped demo executables were 219,480 bytes for Blood and 1,523,872 bytes for Go. Blood linked dynamically and Go linked statically, so the file sizes exclude different dependencies.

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
- The runner compares demo output byte for byte, runs the original multiset tests against indexed Go, and checks every process against an independent Python model. The [Blood tests](tree_test.blood) also check 1,500 mixed updates, split duplicates, extreme integers, range ownership and reuse after deletion.

## What Blood offers here

Blood checks ownership at compile time and produces native code without a garbage collector. In this port, the tree owns all nodes and each range result owns its storage. Only printing requires an I/O service. The compiler, test runner, linter and sanitizers share a single CLI.

These results cover one fixed workload on a shared laptop. Compiler optimizations, allocator behavior, growth policies and runtime costs all contribute. The benchmark cannot attribute the difference to garbage collection alone. [Blood is pre-alpha](https://github.com/anomalyco/blood#readme), with known gaps in ownership checking and no compatibility guarantee before 1.0. Keep the compiler version pinned for repeatable experiments.
