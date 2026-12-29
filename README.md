# B+ tree in Blood

An in-memory B+ tree for signed 64-bit integers, ported from [Go](https://github.com/rushikeshg25/bp-tree). It keeps duplicate keys, scans inclusive ranges and deletes one occurrence at a time.

<p align="center">
  <a href="#measurements"><img src="docs/runtime.svg" width="100%" alt="Median runtime over 12 rounds. Blood took 314.11 ms and Go took 369.57 ms."></a>
</p>

<p align="center">
  <a href="package.blood"><img src="https://img.shields.io/badge/Blood-0.0.26-b32e42" alt="Blood 0.0.26"></a>
  <a href="#reproduce-the-benchmark"><img src="https://img.shields.io/badge/Go-1.27.5-086b80" alt="Go 1.27.5"></a>
  <a href="bench/results.csv"><img src="https://img.shields.io/badge/Benchmark-12_rounds-276447" alt="12 benchmark rounds"></a>
</p>

<p align="center">
  <a href="#measurements">Measurements</a> ·
  <a href="#what-both-trees-optimize">Optimizations</a> ·
  <a href="#run-the-demo">Run the demo</a> ·
  <a href="#reproduce-the-benchmark">Reproduce the benchmark</a>
</p>

## Measurements

Both trees use the same core optimizations. On this workload, Blood took **15.0% less time** overall and used **64.2% less peak memory** than Go. Go finished the 300,000 point searches **3.27 ms** sooner.

| Workload | Blood | Go |
| --- | ---: | ---: |
| 100,000 inserts | **37.12 ms** | 54.16 ms |
| 300,000 point searches | 126.94 ms | **123.67 ms** |
| 50,000 range scans | **68.67 ms** | 83.13 ms |
| 128 successful deletes | **66.83 ms** | 92.96 ms |
| **Total runtime** | **314.11 ms** | 369.57 ms |
| **Peak memory** | **12.05 MiB** | 33.68 MiB |

Each row shows the median of 12 runs on one laptop. Total runtime includes startup, input generation, validation and shutdown, so it differs from the sum of the four operations.

## What both trees optimize

Both [Blood](tree.blood) and [Go](bench/packed/packed.go) use three techniques to reduce memory allocations and repeated trips through the tree.

- **Node storage.** One growable array holds all the nodes. Each node has space for three keys and four child indices. This avoids a separate allocation for each node. The indices stay valid when the array moves.
- **Tree traversal.** Searches and inserts use a loop to move from the root to a leaf. An insert splits a full child on the way down, so it can finish without walking back up the tree.
- **Range scans.** To find keys from 15 through 45, the tree descends once to the first leaf that could contain 15. The scan then follows links between leaves, collecting every matching key, including duplicates. It stops at the first key above 45.

**Deletion is still expensive.** Both trees rebuild from the remaining keys after a successful delete, which costs O(n log n). Go reserves space based on the previous node count. Blood starts with one leaf and grows as needed.

## Run the demo

Install [Blood 0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26) and Clang. Run these commands from the repository root.

```sh
blood check
blood test
blood run
```

The [demo](main.blood) prints the tree after each insertion. It finds 15 and 45 and reports that 10 is missing.

This example shows how duplicates work. The range includes both copies of 15. Deleting 15 leaves one copy.

```blood
test "delete one copy" {
    let tree = BPlusTree.new()
    tree.insert(15)
    tree.insert(15)
    tree.insert(45)
    assert tree.range(15, 45).len() == 3
    assert tree.delete(15)
    assert tree.range(15, 15).len() == 1
}
```

## Reproduce the benchmark

Run the [benchmark](bench/compare.py) from the root of a Git checkout on Linux. It needs an x86-64-v3 CPU, Python 3, Go, Blood, Clang, `taskset` and GNU time at `/usr/bin/time`.

```sh
python3 bench/compare.py --cpu 4 > /tmp/bp-tree-results.csv
```

Omit `--cpu 4` to use the first available CPU.

<details>
<summary>Benchmark setup and raw measurements</summary>

This comparison uses the [recorded samples](bench/results.csv) for [Blood at 953870e](https://github.com/rushikeshg25/bp-tree-blood/commit/953870eb12862d51f66086fd9ebfe47e41b1ebcf) and [Go at b51ab66](https://github.com/rushikeshg25/bp-tree/commit/b51ab66cda1f8074f9c0831e2dce9f21eb47b5a2). The runner verifies the Go source before building. In a fresh CSV, select `blood` for Blood and `go-packed` for Go.

- **Machine.** Intel Core i7-1370P, logical CPU 4, Linux x86-64.
- **Builds.** Blood 0.0.26 with Clang 18.1.3, `BLOOD_CPU=x86-64-v3` and `--release --opt 3`. Go 1.27.5 with `GOAMD64=v3`, `GOMAXPROCS=1` and `-ldflags="-s -w"`.
- **Inputs.** The [Blood driver](bench/benchmark.blood) and [Go driver](bench/packed/main.go) use seed 42. Each range spans 64 integer values. Deletes use a separate tree containing 4,096 keys.
- **Checks.** The runner excludes compilation and one warm-up run per build. It varies the run order and checks each result against a Python model. The [Blood tests](tree_test.blood) also cover 1,500 mixed updates.
- **Demo size.** The stripped Blood executable was 214.34 KiB and the Go executable was 1,488.16 KiB. Blood linked dynamically, so its size excludes shared libraries. Go linked statically.

Blood checks ownership at compile time and runs without a garbage collector. These measurements include compiler, allocator and runtime effects, so they cannot isolate the cost of garbage collection.

</details>
