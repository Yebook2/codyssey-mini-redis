"""체이닝 방식 해시맵.

버킷은 고정 길이 배열이고, 같은 버킷에 모인 항목은 직접 만든 이중 연결 리스트를
재사용해 잇는다. 버킷을 늘릴 때도 체인의 노드를 새로 만들지 않고 그대로 옮긴다.
"""

from .doubly_linked_list import DoublyLinkedList
from .dynamic_array import DynamicArray

_MASK_32 = 0xFFFFFFFF


def hash_key(key):
    """문자열을 32비트 정수로 바꾼다 (FNV-1a + 마지막 섞기).

    바이트마다 XOR 후 큰 소수를 곱하므로 글자 순서가 달라지면 값도 달라진다.
    버킷 번호는 해시의 아래쪽 비트로 정하기 때문에, 끝에서 위쪽 비트를
    아래로 내려 한 번 더 섞는다.
    """
    value = 2166136261
    for byte in key.encode("utf-8", "surrogatepass"):
        value = ((value ^ byte) * 16777619) & _MASK_32
    value ^= value >> 16
    value = (value * 0x85EBCA6B) & _MASK_32
    value ^= value >> 13
    return value


class _Pair:
    """체인에 매달리는 한 항목. 확장할 때 다시 계산하지 않도록 해시도 들고 있다."""

    __slots__ = ("hash", "key", "value")

    def __init__(self, hash_value, key, value):
        self.hash = hash_value
        self.key = key
        self.value = value


class HashMap:
    """문자열 키를 쓰는 해시맵. put/get/remove/contains는 평균 O(1)."""

    INITIAL_BUCKETS = 8
    MAX_LOAD_FACTOR = 0.75

    def __init__(self):
        self._bucket_count = self.INITIAL_BUCKETS
        self._buckets = [None] * self._bucket_count
        self._size = 0

    def put(self, key, value):
        """키에 값을 넣는다. 이미 있으면 값만 바꾼다."""
        hash_value = hash_key(key)
        node = self._find(hash_value, key)
        if node is not None:
            node.data.value = value
            return
        self._chain_for(hash_value).insert_front(_Pair(hash_value, key, value))
        self._size += 1
        if self.load_factor() > self.MAX_LOAD_FACTOR:
            self._resize(self._bucket_count * 2)

    def get(self, key, default=None):
        """키의 값을 돌려준다. 없으면 default."""
        node = self._find(hash_key(key), key)
        return default if node is None else node.data.value

    def remove(self, key):
        """키를 지운다. 지웠으면 True, 원래 없었으면 False."""
        hash_value = hash_key(key)
        node = self._find(hash_value, key)
        if node is None:
            return False
        self._buckets[self._bucket_index(hash_value)].remove_node(node)
        self._size -= 1
        return True

    def contains(self, key):
        return self._find(hash_key(key), key) is not None

    def keys(self):
        """모든 키를 동적 배열에 담아 돌려준다. O(n + 버킷 수)"""
        result = DynamicArray(self._size)
        for chain in self._buckets:
            if chain is not None:
                for pair in chain:
                    result.append(pair.key)
        return result

    def size(self):
        return self._size

    def bucket_count(self):
        return self._bucket_count

    def load_factor(self):
        """버킷 하나에 평균 몇 개가 들어 있는지."""
        return self._size / self._bucket_count

    def _bucket_index(self, hash_value):
        """해시를 버킷 번호로 바꾼다.

        해시는 0 ~ 약 42억이고 버킷은 8개뿐이므로 나머지로 범위를 줄인다.
        예: 해시가 29이고 버킷이 8개면 29 % 8 = 5번, 16개로 늘면 29 % 16 = 13번.
        """
        return hash_value % self._bucket_count

    def _find(self, hash_value, key):
        """키가 들어 있는 체인 노드를 찾는다. 없으면 None."""
        chain = self._buckets[self._bucket_index(hash_value)]
        if chain is None:
            return None
        for node in chain.nodes():
            # 해시(정수)를 먼저 비교하면 문자열 비교 횟수가 줄어든다.
            if node.data.hash == hash_value and node.data.key == key:
                return node
        return None

    def _chain_for(self, hash_value):
        """해시에 해당하는 체인. 처음 쓰는 버킷이면 이때 만든다."""
        index = self._bucket_index(hash_value)
        if self._buckets[index] is None:
            self._buckets[index] = DoublyLinkedList()
        return self._buckets[index]

    def _resize(self, new_count):
        """버킷 수를 바꾸고 모든 체인 노드를 새 버킷으로 옮긴다(리해시). O(n)

        1. 새 크기의 빈 버킷 배열을 만든다.
        2. 옛 버킷을 0번부터 돌며 체인의 노드를 하나씩 떼어 낸다.
        3. 저장해 둔 해시로 새 버킷 번호를 구해, 떼어 낸 노드를 그대로 이어 단다.

        노드와 항목은 새로 만들지 않고 prev/next만 바꾼다.
        버킷 수가 달라지면 나머지도 달라지므로 모든 노드를 다시 확인해야 한다.
        """
        old_buckets = self._buckets
        self._bucket_count = new_count
        self._buckets = [None] * new_count
        for chain in old_buckets:
            if chain is not None:
                for node in chain.nodes():
                    chain.remove_node(node)
                    self._chain_for(node.data.hash).attach_front(node)

    def __len__(self):
        return self._size
