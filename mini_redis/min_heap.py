"""TTL 관리용 최소 힙.

완전 이진 트리를 배열로 표현한다. i번 노드의 부모는 (i - 1) // 2,
자식은 2i + 1과 2i + 2에 있다. 맨 위(0번)에는 항상 가장 빨리 만료될 키가 온다.
"""

from .dynamic_array import DynamicArray


class HeapItem:
    """(expire_at, key) 한 쌍. index는 지금 배열의 몇 번 칸에 있는지다."""

    __slots__ = ("expire_at", "key", "index")

    def __init__(self, expire_at, key):
        self.expire_at = expire_at
        self.key = key
        self.index = -1

    def comes_before(self, other):
        """만료가 빠른 쪽이 먼저. 시각이 같으면 키 순서로 정한다."""
        if self.expire_at != other.expire_at:
            return self.expire_at < other.expire_at
        return self.key < other.key


class MinHeap:
    """expire_at이 가장 작은 항목을 바로 볼 수 있는 힙."""

    def __init__(self):
        self._items = DynamicArray()

    def push(self, expire_at, key):
        """항목을 넣고 HeapItem을 돌려준다. 이걸 들고 있으면 나중에 remove할 수 있다. O(log n)"""
        item = HeapItem(expire_at, key)
        item.index = len(self._items)
        self._items.append(item)
        self._heapify_up(item.index)
        return item

    def peek(self):
        """가장 빨리 만료될 항목. 비어 있으면 None. O(1)"""
        return self._items.get(0) if len(self._items) else None

    def pop(self):
        """가장 빨리 만료될 항목을 꺼낸다. 비어 있으면 None. O(log n)"""
        item = self.peek()
        if item is not None:
            self.remove(item)
        return item

    def remove(self, item):
        """가운데에 있는 항목도 바로 뺀다. O(log n)

        index를 알고 있어서 찾는 과정이 필요 없다. 맨 뒤 항목을 빈자리로 옮긴 뒤,
        그 값이 부모보다 작을 수도 자식보다 클 수도 있어 양쪽으로 정리한다.
        """
        index = item.index
        if not 0 <= index < len(self._items) or self._items.get(index) is not item:
            raise ValueError("item is not in this heap")
        last_index = len(self._items) - 1
        self._swap(index, last_index)
        self._items.remove(last_index)
        item.index = -1
        if index < last_index:
            self._heapify_up(index)
            self._heapify_down(index)

    def size(self):
        return len(self._items)

    def _heapify_up(self, index):
        """부모보다 먼저 와야 하면 위로 올린다."""
        while index > 0:
            parent = (index - 1) // 2
            if not self._items.get(index).comes_before(self._items.get(parent)):
                break
            self._swap(index, parent)
            index = parent

    def _heapify_down(self, index):
        """자식 중 더 작은 쪽과 자리를 바꾸며 아래로 내린다."""
        size = len(self._items)
        while True:
            smallest = index
            for child in range(2 * index + 1, min(2 * index + 3, size)):
                if self._items.get(child).comes_before(self._items.get(smallest)):
                    smallest = child
            if smallest == index:
                break
            self._swap(index, smallest)
            index = smallest

    def _swap(self, a, b):
        first, second = self._items.get(a), self._items.get(b)
        self._items.set(a, second)
        self._items.set(b, first)
        first.index = b
        second.index = a

    def __len__(self):
        return len(self._items)
