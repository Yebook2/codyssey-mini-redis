"""자료구조 단위 테스트."""

import random
import unittest

from bonus.binary_tree import BinaryTree, inorder, level_order, postorder, preorder
from bonus.bst import BinarySearchTree
from mini_redis.doubly_linked_list import DoublyLinkedList
from mini_redis.dynamic_array import DynamicArray
from mini_redis.hash_map import HashMap, hash_key
from mini_redis.min_heap import MinHeap


class DynamicArrayTest(unittest.TestCase):
    def test_grows_by_two(self):
        array = DynamicArray(2)
        for i in range(5):
            array.append(i)
        self.assertEqual(array.capacity(), 8)
        self.assertEqual(list(array), [0, 1, 2, 3, 4])

    def test_set_and_remove(self):
        array = DynamicArray()
        for i in range(4):
            array.append(i)
        array.set(0, 9)
        self.assertEqual(array.remove(1), 1)
        self.assertEqual(list(array), [9, 2, 3])
        with self.assertRaises(IndexError):
            array.get(3)


class DoublyLinkedListTest(unittest.TestCase):
    def check(self, linked, expected):
        """앞에서 읽은 순서와 뒤에서 읽은 순서가 모두 맞는지 본다."""
        self.assertEqual(list(linked), expected)
        self.assertEqual(len(linked), len(expected))
        backward = []
        node = linked.last_node()
        while node is not None and node.prev is not None:
            backward.append(node.data)
            node = node.prev
        self.assertEqual(backward, expected[::-1])

    def test_insert_and_remove_both_ends(self):
        linked = DoublyLinkedList()
        linked.insert_back(2)
        linked.insert_front(1)
        linked.insert_back(3)
        self.check(linked, [1, 2, 3])
        self.assertEqual(linked.remove_front(), 1)
        self.assertEqual(linked.remove_back(), 3)
        self.check(linked, [2])
        linked.remove_front()
        self.assertIsNone(linked.remove_front())
        self.assertIsNone(linked.remove_back())
        self.check(linked, [])

    def test_remove_node_and_move_to_front(self):
        linked = DoublyLinkedList()
        first = linked.insert_back("a")
        middle = linked.insert_back("b")
        last = linked.insert_back("c")
        linked.move_to_front(last)
        self.check(linked, ["c", "a", "b"])
        linked.move_to_front(last)  # 이미 맨 앞이어도 문제없어야 한다
        self.check(linked, ["c", "a", "b"])
        linked.remove_node(first)
        self.check(linked, ["c", "b"])
        with self.assertRaises(ValueError):
            linked.remove_node(first)
        self.assertEqual(middle.data, "b")

    def test_attach_front_reuses_node(self):
        source, target = DoublyLinkedList(), DoublyLinkedList()
        node = source.insert_front("a")
        with self.assertRaises(ValueError):
            target.attach_front(node)  # 아직 다른 리스트에 달려 있다
        source.remove_node(node)
        target.insert_front("b")
        self.assertIs(target.attach_front(node), node)
        self.check(source, [])
        self.check(target, ["a", "b"])


class HashMapTest(unittest.TestCase):
    def test_put_get_overwrite_remove(self):
        table = HashMap()
        table.put("a", 1)
        table.put("a", 2)
        self.assertEqual(table.get("a"), 2)
        self.assertEqual(table.size(), 1)
        self.assertTrue(table.remove("a"))
        self.assertFalse(table.remove("a"))
        self.assertFalse(table.contains("a"))
        self.assertIsNone(table.get("a"))

    def test_resizes_only_after_load_factor_exceeds_075(self):
        table = HashMap()
        for i in range(6):
            table.put("k{}".format(i), i)
        self.assertEqual((table.load_factor(), table.bucket_count()), (0.75, 8))
        table.put("k6", 6)
        self.assertEqual(table.bucket_count(), 16)
        for i in range(7):
            self.assertEqual(table.get("k{}".format(i)), i)

    def test_resize_moves_same_nodes(self):
        """버킷을 늘려도 체인 노드를 새로 만들지 않고 옮기기만 한다."""
        table = HashMap()
        keys = ["k{}".format(i) for i in range(6)]
        for key in keys:
            table.put(key, key)
        before = [table._find(hash_key(key), key) for key in keys]
        table.put("k6", "k6")
        self.assertEqual(table.bucket_count(), 16)
        for key, node in zip(keys, before):
            self.assertIs(table._find(hash_key(key), key), node)
            self.assertIn(node, list(table._buckets[hash_key(key) % 16].nodes()))
        self.assertEqual(sum(len(c) for c in table._buckets if c is not None), 7)

    def test_collisions_in_one_bucket(self):
        """같은 버킷에 들어가는 키만 골라 넣어도 서로 섞이지 않는다."""
        table = HashMap()
        same = [k for k in ("c{}".format(i) for i in range(200)) if hash_key(k) % 8 == 3][:5]
        for key in same:
            table.put(key, key.upper())
        self.assertEqual(table.bucket_count(), 8)
        table.remove(same[2])
        for key in same:
            self.assertEqual(table.get(key), None if key == same[2] else key.upper())

    def test_many_keys(self):
        table = HashMap()
        for i in range(5000):
            table.put("user:{}".format(i), i)
        self.assertEqual(sorted(table.keys()), sorted("user:{}".format(i) for i in range(5000)))
        self.assertLessEqual(table.load_factor(), 0.75)
        longest = max(len(chain) for chain in table._buckets if chain is not None)
        self.assertLess(longest, 10)  # 비슷한 키도 고르게 퍼진다


class MinHeapTest(unittest.TestCase):
    def test_pops_in_order(self):
        heap = MinHeap()
        for expire_at, key in ((5, "e"), (1, "b"), (3, "c"), (1, "a")):
            heap.push(expire_at, key)
        self.assertEqual(heap.peek().key, "a")
        self.assertEqual([heap.pop().key for _ in range(4)], ["a", "b", "c", "e"])
        self.assertIsNone(heap.pop())
        self.assertIsNone(heap.peek())

    def test_random_push_remove_pop(self):
        rng = random.Random(7)
        for _ in range(200):
            heap = MinHeap()
            items = [heap.push(rng.randrange(20), str(i)) for i in range(30)]
            rng.shuffle(items)
            for item in items[:12]:
                heap.remove(item)
            with self.assertRaises(ValueError):
                heap.remove(items[0])
            expected = sorted((item.expire_at, item.key) for item in items[12:])
            popped = [heap.pop() for _ in range(heap.size())]
            self.assertEqual([(item.expire_at, item.key) for item in popped], expected)


class TreeTest(unittest.TestCase):
    def test_traversals(self):
        tree = BinaryTree()
        for i in range(1, 7):
            tree.insert(i)
        self.assertEqual(list(preorder(tree.root)), [1, 2, 4, 5, 3, 6])
        self.assertEqual(list(inorder(tree.root)), [4, 2, 5, 1, 6, 3])
        self.assertEqual(list(postorder(tree.root)), [4, 5, 2, 6, 3, 1])
        self.assertEqual(list(level_order(tree.root)), [1, 2, 3, 4, 5, 6])
        self.assertEqual(list(level_order(None)), [])

    def test_bst_random(self):
        rng = random.Random(3)
        for _ in range(200):
            tree = BinarySearchTree()
            values = rng.sample(range(100), 25)
            for value in values:
                self.assertTrue(tree.insert(value))
            self.assertFalse(tree.insert(values[0]))
            for value in values[:10]:
                self.assertTrue(tree.delete(value))
                self.assertFalse(tree.search(value))
            left = sorted(values[10:])
            self.assertEqual(list(tree.sorted_values()), left)
            self.assertEqual(list(tree.range(20, 60)), [v for v in left if 20 <= v <= 60])


if __name__ == "__main__":
    unittest.main()
