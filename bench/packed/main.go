// The runner builds this file once with ../original/lib.go and once with packed.go.
package main

import (
	"fmt"
	"time"
)

func checksum(values []int) int {
	hash := 0
	for _, v := range values {
		hash = (hash*31 + v + 100001) % 1000000007
	}
	return hash
}

func main() {
	const n = 100000
	keys := make([]int, 4*n)
	state := 42
	for i := range keys {
		state = (state * 48271) % 2147483647
		keys[i] = state%200000 - 100000
	}

	tree := NewBPlusTree()
	start := time.Now()
	for _, key := range keys[:n] {
		tree.Insert(key)
	}
	insertNS := time.Since(start).Nanoseconds()

	hits := 0
	start = time.Now()
	for i, key := range keys[n:] {
		if tree.Search(key) {
			hits += i + 1
		}
	}
	searchNS := time.Since(start).Nanoseconds()

	sum := 0
	start = time.Now()
	for _, key := range keys[n : n+50000] {
		for _, v := range tree.Range(key, key+63) {
			sum += v + 100001
		}
	}
	rangeNS := time.Since(start).Nanoseconds()
	insertHash := checksum(tree.Range(-100000, 99999))

	small := NewBPlusTree()
	for _, key := range keys[:4096] {
		small.Insert(key)
	}
	start = time.Now()
	for _, key := range keys[:128] {
		if !small.Delete(key) {
			panic("missing key")
		}
	}
	deleteNS := time.Since(start).Nanoseconds()
	deleteHash := checksum(small.Range(-100000, 99999))

	fmt.Println("insert", insertNS, insertHash)
	fmt.Println("search", searchNS, hits)
	fmt.Println("range", rangeNS, sum)
	fmt.Println("delete", deleteNS, deleteHash)
}
