// Go control for the Blood port. Use the same indexed nodes, fixed arrays,
// iterative descent and rebuild-on-delete strategy. The original stays in lib.go.
package main

const end = -1

type node struct {
	keys     [3]int
	children [4]int
	count    int
	next     int
	leaf     bool
}

type BPlusTree struct {
	nodes []node
	root  int
}

func NewBPlusTree() *BPlusTree {
	return &BPlusTree{nodes: []node{{leaf: true, next: end}}}
}

func (t *BPlusTree) split(parent, pos int) {
	left := t.nodes[parent].children[pos]
	right := len(t.nodes)
	separator := t.nodes[left].keys[1]
	sibling := node{leaf: t.nodes[left].leaf, next: end}
	if sibling.leaf {
		sibling.keys[0] = separator
		sibling.keys[1] = t.nodes[left].keys[2]
		sibling.count = 2
		sibling.next = t.nodes[left].next
		t.nodes[left].next = right
	} else {
		sibling.keys[0] = t.nodes[left].keys[2]
		sibling.children[0] = t.nodes[left].children[2]
		sibling.children[1] = t.nodes[left].children[3]
		sibling.count = 1
	}
	t.nodes[left].count = 1
	t.nodes = append(t.nodes, sibling)

	p := &t.nodes[parent]
	for i := p.count; i > pos; i-- {
		p.keys[i] = p.keys[i-1]
		p.children[i+1] = p.children[i]
	}
	p.keys[pos] = separator
	p.children[pos+1] = right
	p.count++
}

func (n *node) childSlot(key int, equalRight bool) int {
	i := 0
	for i < n.count {
		if n.keys[i] > key || (!equalRight && n.keys[i] == key) {
			break
		}
		i++
	}
	return i
}

func (t *BPlusTree) Insert(key int) {
	if t.nodes[t.root].count == 3 {
		parent := node{next: end}
		parent.children[0] = t.root
		t.root = len(t.nodes)
		t.nodes = append(t.nodes, parent)
		t.split(t.root, 0)
	}
	id := t.root
	for !t.nodes[id].leaf {
		pos := t.nodes[id].childSlot(key, true)
		child := t.nodes[id].children[pos]
		if t.nodes[child].count == 3 {
			t.split(id, pos)
			if key >= t.nodes[id].keys[pos] {
				pos++
			}
		}
		id = t.nodes[id].children[pos]
	}
	n := &t.nodes[id]
	i := n.count
	for i > 0 && n.keys[i-1] >= key {
		n.keys[i] = n.keys[i-1]
		i--
	}
	n.keys[i] = key
	n.count++
}

func (t *BPlusTree) findLeaf(key int, equalRight bool) int {
	id := t.root
	for !t.nodes[id].leaf {
		pos := t.nodes[id].childSlot(key, equalRight)
		id = t.nodes[id].children[pos]
	}
	return id
}

func (t *BPlusTree) Search(key int) bool {
	n := &t.nodes[t.findLeaf(key, true)]
	for _, v := range n.keys[:n.count] {
		if v == key {
			return true
		}
	}
	return false
}

func (t *BPlusTree) Range(low, high int) []int {
	result := []int{}
	if low > high {
		return result
	}
	for id := t.findLeaf(low, false); id != end; id = t.nodes[id].next {
		n := &t.nodes[id]
		for _, key := range n.keys[:n.count] {
			if key > high {
				return result
			}
			if key >= low {
				result = append(result, key)
			}
		}
	}
	return result
}

func (t *BPlusTree) Delete(key int) bool {
	keys := []int{}
	found := false
	id := t.root
	for !t.nodes[id].leaf {
		id = t.nodes[id].children[0]
	}
	for ; id != end; id = t.nodes[id].next {
		n := &t.nodes[id]
		for _, v := range n.keys[:n.count] {
			if !found && v == key {
				found = true
			} else {
				keys = append(keys, v)
			}
		}
	}
	if !found {
		return false
	}
	*t = *NewBPlusTree()
	for _, v := range keys {
		t.Insert(v)
	}
	return true
}
