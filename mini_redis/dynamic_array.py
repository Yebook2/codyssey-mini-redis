"""동적 배열.

고정 길이 배열([None] * n)만 저장소로 쓰고, 늘리고 줄이는 일은 직접 한다.
힙의 내부 저장소와 명령어 인자 목록, KEYS 결과를 담는 데 쓰인다.
"""


class DynamicArray:
    """가득 차면 용량을 2배로 늘리는 배열."""

    def __init__(self, capacity=8):
        self._capacity = max(1, capacity)
        self._slots = [None] * self._capacity
        self._size = 0

    def append(self, value):
        """맨 뒤에 추가한다. 확장이 가끔 일어나므로 분할 상환 O(1)."""
        if self._size == self._capacity:
            self._grow()
        self._slots[self._size] = value
        self._size += 1

    def get(self, index):
        """index 위치의 값을 돌려준다. O(1)"""
        self._check(index)
        return self._slots[index]

    def set(self, index, value):
        """index 위치의 값을 바꾼다. O(1)"""
        self._check(index)
        self._slots[index] = value

    def remove(self, index):
        """index 위치의 값을 빼고 뒤쪽을 한 칸씩 당긴다. O(n), 맨 뒤는 O(1)"""
        self._check(index)
        value = self._slots[index]
        for i in range(index, self._size - 1):
            self._slots[i] = self._slots[i + 1]
        self._size -= 1
        self._slots[self._size] = None
        return value

    def capacity(self):
        return self._capacity

    def _grow(self):
        """2배 크기의 새 배열을 만들고 값을 옮긴다."""
        self._capacity *= 2
        slots = [None] * self._capacity
        for i in range(self._size):
            slots[i] = self._slots[i]
        self._slots = slots

    def _check(self, index):
        if not 0 <= index < self._size:
            raise IndexError("index out of range")

    def __len__(self):
        return self._size

    def __iter__(self):
        for i in range(self._size):
            yield self._slots[i]
