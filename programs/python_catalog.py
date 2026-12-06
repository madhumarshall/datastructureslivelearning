from __future__ import annotations

from programs.catalog import source


PYTHON_PROGRAMS: dict[str, str] = {
    "array": source("""
        from array import array

        values = array("i", [3, 7, 12, 18, 25, 0])
        index = 2
        for current in range(5, index, -1):
            values[current] = values[current - 1]
        values[index] = 42
        print(list(values))
    """),
    "vector": source("""
        values = [3, 7, 12, 18, 25]
        values.insert(2, 42)
        values.remove(12)
        print(values)
    """),
    "singly_linked_list": source("""
        class Node:
            def __init__(self, value):
                self.value = value
                self.next = None

        head = None
        for value in (25, 12, 7):
            node = Node(value)
            node.next = head
            head = node

        current = head
        while current:
            print(current.value, end=" ")
            current = current.next
        print()
    """),
    "doubly_linked_list": source("""
        class Node:
            def __init__(self, value):
                self.value = value
                self.previous = None
                self.next = None

        first, second = Node(3), Node(12)
        first.next, second.previous = second, first
        node = Node(7)
        node.previous, node.next = first, second
        first.next, second.previous = node, node

        current = first
        while current:
            print(current.value, end=" ")
            current = current.next
        print()
    """),
    "circular_list": source("""
        class Node:
            def __init__(self, value):
                self.value = value
                self.next = None

        head = Node(3)
        second, third = Node(7), Node(12)
        head.next, second.next, third.next = second, third, head
        current = head
        while True:
            print(current.value, end=" ")
            current = current.next
            if current is head:
                break
        print()
    """),
    "stack": source("""
        stack = []
        stack.append(3)
        stack.append(7)
        stack.append(12)
        print("top before pop", stack[-1])
        stack.pop()
        print("top after pop", stack[-1])
    """),
    "queue": source("""
        from collections import deque

        jobs = deque(["parse", "compile", "test"])
        while jobs:
            print(jobs.popleft())
    """),
    "deque": source("""
        from collections import deque

        values = deque([7, 12])
        values.appendleft(3)
        values.append(18)
        print(values[0], values[-1])
    """),
    "hash_set": source("""
        seen = {3, 7, 12}
        inserted = 7 not in seen
        seen.add(7)
        print("duplicate accepted", inserted)
        print("contains 12", 12 in seen)
    """),
    "hash_map": source("""
        from collections import Counter

        frequency = Counter(["red", "blue", "red"])
        print("red", frequency["red"])
    """),
    "hash_table": source("""
        buckets = [[] for _ in range(8)]
        for key in (3, 11, 19):
            buckets[key % len(buckets)].append(key)
        print(buckets[3])
    """),
    "binary_tree": source("""
        class Node:
            def __init__(self, value):
                self.value = value
                self.left = None
                self.right = None

        def inorder(node):
            if node is None:
                return
            inorder(node.left)
            print(node.value, end=" ")
            inorder(node.right)

        root = Node(7)
        root.left, root.right = Node(3), Node(12)
        inorder(root)
        print()
    """),
    "bst": source("""
        class Node:
            def __init__(self, key):
                self.key = key
                self.left = self.right = None

        def insert(node, key):
            if node is None:
                return Node(key)
            if key < node.key:
                node.left = insert(node.left, key)
            elif key > node.key:
                node.right = insert(node.right, key)
            return node

        def contains(node, key):
            if node is None:
                return False
            if key == node.key:
                return True
            return contains(node.left, key) if key < node.key else contains(node.right, key)

        root = None
        for key in (7, 3, 12, 1, 9):
            root = insert(root, key)
        print(contains(root, 9))
    """),
    "avl": source("""
        class Node:
            def __init__(self, key):
                self.key, self.height = key, 1
                self.left = self.right = None

        def height(node):
            return node.height if node else 0

        def refresh(node):
            node.height = 1 + max(height(node.left), height(node.right))

        def rotate_right(y):
            x, y.left = y.left, y.left.right
            x.right, y = y, refresh(y) or y
            refresh(x)
            return x

        def rotate_left(x):
            y, x.right = x.right, x.right.left
            y.left, x = x, refresh(x) or x
            refresh(y)
            return y

        def insert(node, key):
            if node is None:
                return Node(key)
            if key < node.key:
                node.left = insert(node.left, key)
            else:
                node.right = insert(node.right, key)
            refresh(node)
            balance = height(node.left) - height(node.right)
            if balance > 1:
                if key > node.left.key:
                    node.left = rotate_left(node.left)
                return rotate_right(node)
            if balance < -1:
                if key < node.right.key:
                    node.right = rotate_right(node.right)
                return rotate_left(node)
            return node

        root = None
        for key in (10, 20, 30):
            root = insert(root, key)
        print("root", root.key, "height", root.height)
    """),
    "heap": source("""
        import heapq

        heap = []
        for value in (12, 3, 18, 7):
            heapq.heappush(heap, value)
        while heap:
            print(heapq.heappop(heap), end=" ")
        print()
    """),
    "trie": source("""
        class Node:
            def __init__(self):
                self.next = {}
                self.terminal = False

        def insert(root, word):
            for character in word:
                root = root.next.setdefault(character, Node())
            root.terminal = True

        def contains(root, word):
            for character in word:
                root = root.next.get(character)
                if root is None:
                    return False
            return root.terminal

        root = Node()
        insert(root, "car")
        insert(root, "cart")
        print(contains(root, "car"))
    """),
    "graph_list": source("""
        graph = [[] for _ in range(5)]
        for left, right in ((0, 1), (1, 2), (0, 3), (3, 4)):
            graph[left].append(right)
            graph[right].append(left)
        for vertex, neighbors in enumerate(graph):
            print(vertex, neighbors)
    """),
    "graph_matrix": source("""
        matrix = [[0] * 4 for _ in range(4)]
        matrix[0][1] = matrix[1][0] = 1
        print("edge 0-1?", matrix[0][1])
    """),
    "bfs": source("""
        from collections import deque

        graph = [[1, 3], [0, 2], [1], [0, 4], [3]]
        seen = {0}
        work = deque([0])
        while work:
            vertex = work.popleft()
            print(vertex, end=" ")
            for neighbor in graph[vertex]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    work.append(neighbor)
        print()
    """),
    "dfs": source("""
        graph = [[1, 3], [0, 2], [1], [0, 4], [3]]
        seen = set()

        def visit(vertex):
            seen.add(vertex)
            print(vertex, end=" ")
            for neighbor in graph[vertex]:
                if neighbor not in seen:
                    visit(neighbor)

        visit(0)
        print()
    """),
    "segment_tree": source("""
        values = [3, 7, 12, 18]
        tree = [0] * (4 * len(values))

        def build(node, left, right):
            if left == right:
                tree[node] = values[left]
                return
            middle = (left + right) // 2
            build(node * 2, left, middle)
            build(node * 2 + 1, middle + 1, right)
            tree[node] = tree[node * 2] + tree[node * 2 + 1]

        build(1, 0, len(values) - 1)
        print("total", tree[1])
    """),
    "fenwick_tree": source("""
        class Fenwick:
            def __init__(self, size):
                self.bit = [0] * (size + 1)

            def add(self, index, delta):
                index += 1
                while index < len(self.bit):
                    self.bit[index] += delta
                    index += index & -index

            def prefix(self, index):
                index += 1
                total = 0
                while index:
                    total += self.bit[index]
                    index -= index & -index
                return total

        tree = Fenwick(5)
        for index in range(5):
            tree.add(index, index + 1)
        print(tree.prefix(3))
    """),
    "union_find": source("""
        class DisjointSet:
            def __init__(self, size):
                self.parent = list(range(size))

            def find(self, value):
                if self.parent[value] != value:
                    self.parent[value] = self.find(self.parent[value])
                return self.parent[value]

            def union(self, left, right):
                left, right = self.find(left), self.find(right)
                if left != right:
                    self.parent[right] = left

        sets = DisjointSet(6)
        sets.union(0, 1)
        sets.union(1, 4)
        print(sets.find(0) == sets.find(4))
    """),
    "bloom_filter": source("""
        class BloomFilter:
            def __init__(self, size=64):
                self.bits = [False] * size

            def hashes(self, value):
                return hash(value) % len(self.bits), sum(map(ord, value)) % len(self.bits)

            def add(self, value):
                for index in self.hashes(value):
                    self.bits[index] = True

            def might_contain(self, value):
                return all(self.bits[index] for index in self.hashes(value))

        values = BloomFilter()
        values.add("approved")
        print(values.might_contain("approved"))
    """),
    "skip_list": source("""
        import random

        class Node:
            def __init__(self, key, level):
                self.key = key
                self.next = [None] * level

        class SkipList:
            def __init__(self):
                self.head = Node(float("-inf"), 4)
                self.random = random.Random(1)

            def add(self, key):
                level = self.random.randint(1, 4)
                node, current = Node(key, level), self.head
                for lane in range(level - 1, -1, -1):
                    while current.next[lane] and current.next[lane].key < key:
                        current = current.next[lane]
                    node.next[lane], current.next[lane] = current.next[lane], node

            def contains(self, key):
                current = self.head
                for lane in range(3, -1, -1):
                    while current.next[lane] and current.next[lane].key < key:
                        current = current.next[lane]
                return current.next[0] is not None and current.next[0].key == key

        values = SkipList()
        for value in (3, 12, 7):
            values.add(value)
        print(values.contains(7))
    """),
}


def python_program(structure_id: str) -> str:
    try:
        return PYTHON_PROGRAMS[structure_id]
    except KeyError as exc:
        raise ValueError(f"No Python complete program for {structure_id!r}") from exc
