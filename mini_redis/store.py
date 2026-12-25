"""데이터 저장소. 해시맵, LRU 리스트, TTL 힙을 한꺼번에 관리한다.

    해시맵    key -> LRU 리스트의 노드
    LRU 리스트  노드.data = Entry (맨 앞이 최근에 쓴 키, 맨 뒤가 가장 오래된 키)
    TTL 힙    만료 시간이 있는 키만 들어 있음

키를 지우는 길은 _delete_node 하나뿐이다. DEL이든 만료든 LRU 제거든
이 함수를 거치므로 세 구조와 used_memory가 서로 어긋나지 않는다.
"""

import time

from .doubly_linked_list import DoublyLinkedList
from .hash_map import HashMap
from .min_heap import MinHeap


class OutOfMemoryError(Exception):
    """항목 하나가 maxmemory보다 커서 저장할 수 없을 때."""


def entry_size(key, value):
    """used_memory 계산 기준: 키와 값의 UTF-8 바이트 수 합."""
    return len(key.encode("utf-8", "surrogatepass")) + len(
        value.encode("utf-8", "surrogatepass")
    )


class Entry:
    """저장된 키 하나의 정보."""

    __slots__ = ("key", "value", "size", "ttl_item")

    def __init__(self, key, value, size):
        self.key = key
        self.value = value
        self.size = size
        self.ttl_item = None  # 만료 시간이 있으면 힙에 들어 있는 HeapItem


class Store:
    """Mini Redis의 데이터와 메모리, 만료 시간을 관리한다."""

    def __init__(self, clock=time.monotonic):
        # 시스템 시계를 바꿔도 TTL이 흔들리지 않도록 monotonic을 쓴다.
        # 테스트에서는 가짜 시계를 넣는다.
        self._clock = clock
        self._map = HashMap()
        self._lru = DoublyLinkedList()
        self._ttl = MinHeap()
        self.maxmemory = 0  # 0이면 무제한
        self.used_memory = 0
        self.evicted_keys = 0

    # ---- 기본 명령 ----

    def set(self, key, value):
        """값을 저장한다. 기존 TTL은 지우고, 넘친 만큼 오래된 키를 제거한다.

        순서: 만료 정리 -> OOM 검사 -> 저장 -> used_memory 갱신 -> LRU 제거
        새 키를 맨 앞에 둔 다음에 제거하므로, 맨 뒤부터 지워도 방금 넣은 키는 남는다.
        """
        # 1. 만료된 키를 먼저 비워, 살아 있는 키가 괜히 제거되지 않게 한다.
        self.purge_expired()
        # 2. 혼자서도 못 들어가는 항목은 저장하기 전에 거절한다.
        size = entry_size(key, value)
        if self.maxmemory > 0 and size > self.maxmemory:
            # 아무것도 건드리기 전에 거절하므로 기존 값은 그대로 남는다.
            raise OutOfMemoryError()

        # 3. 저장하고 used_memory를 바로 맞춘다. 4번의 제거 조건이 이 값을 본다.
        node = self._map.get(key)
        if node is None:
            self._map.put(key, self._lru.insert_front(Entry(key, value, size)))
            self.used_memory += size
        else:
            entry = node.data
            self._clear_ttl(entry)
            self.used_memory += size - entry.size
            entry.value = value
            entry.size = size
            self._lru.move_to_front(node)
        # 4. 넘친 만큼 제거한다.
        self._evict()

    def get(self, key):
        """값을 돌려주고 최근에 쓴 키로 표시한다. 없으면 None.

        순서: 만료 확인과 삭제 -> 키 찾기 -> LRU 갱신 -> 값 반환
        만료된 키는 첫 단계에서 지워지므로 LRU를 갱신하지 않고 None이 된다.
        """
        node = self._live_node(key)
        if node is None:
            return None
        self._lru.move_to_front(node)
        return node.data.value

    def delete(self, key):
        """지웠으면 True."""
        node = self._live_node(key)
        if node is None:
            return False
        self._delete_node(node)
        return True

    def exists(self, key):
        return self._live_node(key) is not None

    def size(self):
        self.purge_expired()
        return self._map.size()

    def keys(self):
        self.purge_expired()
        return self._map.keys()

    # ---- TTL ----

    def expire(self, key, seconds):
        """만료 시간을 정한다. 키가 없으면 False. 0 이하면 바로 지운다."""
        node = self._live_node(key)
        if node is None:
            return False
        if seconds <= 0:
            self._delete_node(node)
            return True
        entry = node.data
        self._clear_ttl(entry)
        entry.ttl_item = self._ttl.push(self._clock() + seconds, key)
        return True

    def ttl(self, key):
        """남은 초. 키가 없으면 -2, 만료 시간이 없으면 -1.

        소수점은 Redis처럼 반올림한다.
        """
        node = self._live_node(key)
        if node is None:
            return -2
        item = node.data.ttl_item
        if item is None:
            return -1
        return int(max(0, item.expire_at - self._clock()) + 0.5)

    def purge_expired(self):
        """만료된 키를 모두 지운다.

        힙의 맨 위가 아직 만료되지 않았다면 나머지도 전부 안 된 것이므로 바로 멈춘다.
        """
        now = self._clock()
        item = self._ttl.peek()
        while item is not None and item.expire_at <= now:
            self._delete_node(self._map.get(item.key))
            item = self._ttl.peek()

    # ---- 내부 동작 ----

    def _live_node(self, key):
        """만료된 키를 먼저 정리한 뒤 노드를 찾는다. 키를 쓰는 명령은 모두 여기서 시작한다."""
        self.purge_expired()
        return self._map.get(key)

    def _evict(self):
        """used_memory가 maxmemory 이하가 될 때까지 LRU 리스트의 뒤에서부터 지운다.

        GET이나 SET을 할 때마다 그 키를 맨 앞으로 옮기므로,
        맨 뒤에는 항상 가장 오래 쓰지 않은 키가 있다.
        """
        if self.maxmemory == 0:
            return
        while self.used_memory > self.maxmemory:
            self._delete_node(self._lru.last_node())  # 여기서 used_memory가 줄어든다
            self.evicted_keys += 1

    def _delete_node(self, node):
        """해시맵, LRU 리스트, TTL 힙에서 함께 지우고 used_memory를 줄인다."""
        entry = node.data
        self._clear_ttl(entry)
        self._lru.remove_node(node)
        self._map.remove(entry.key)
        self.used_memory -= entry.size

    def _clear_ttl(self, entry):
        if entry.ttl_item is not None:
            self._ttl.remove(entry.ttl_item)
            entry.ttl_item = None
