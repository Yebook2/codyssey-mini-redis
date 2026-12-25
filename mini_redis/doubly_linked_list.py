"""이중 연결 리스트.

해시맵의 체인, LRU 순서, Pub/Sub 메시지 큐가 모두 이 클래스를 쓴다.
"""


class Node:
    """앞뒤 노드를 가리키는 노드."""

    __slots__ = ("prev", "next", "data")

    def __init__(self, data=None):
        self.prev = None
        self.next = None
        self.data = data


class DoublyLinkedList:
    """양 끝에 빈 노드(sentinel)를 둔 이중 연결 리스트.

    실제 노드의 앞뒤에는 항상 다른 노드가 있으므로
    맨 앞/맨 뒤/원소 1개 같은 경우를 따로 처리하지 않아도 된다.
    아래의 삽입, 삭제, 이동은 모두 포인터 몇 개만 바꾸므로 O(1)이다.
    """

    def __init__(self):
        self._head = Node()
        self._tail = Node()
        self._head.next = self._tail
        self._tail.prev = self._head
        self._size = 0

    def insert_front(self, data):
        """맨 앞에 새 노드를 만들어 넣고, 그 노드를 돌려준다.

        LRU 리스트에서는 방금 저장한 키를 맨 앞(가장 최근)에 둘 때,
        해시맵 체인에서는 버킷에 새 항목을 이어 달 때 쓴다.
        """
        return self._link_after(self._head, Node(data))

    def insert_back(self, data):
        """맨 뒤에 넣고, 만들어진 노드를 돌려준다."""
        return self._link_after(self._tail.prev, Node(data))

    def remove_front(self):
        """맨 앞의 data를 꺼낸다. 비어 있으면 None."""
        if self._size == 0:
            return None
        return self.remove_node(self._head.next)

    def remove_back(self):
        """맨 뒤의 data를 꺼낸다. 비어 있으면 None."""
        if self._size == 0:
            return None
        return self.remove_node(self._tail.prev)

    def remove_node(self, node):
        """이 리스트에 들어 있는 노드를 떼어 내고 data를 돌려준다."""
        if node.prev is None or node.next is None:
            raise ValueError("node is not linked")
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None
        self._size -= 1
        return node.data

    def move_to_front(self, node):
        """노드를 맨 앞으로 옮긴다. 노드 객체는 그대로 재사용한다."""
        self.remove_node(node)
        self.attach_front(node)

    def attach_front(self, node):
        """떼어 낸 노드를 새로 만들지 않고 그대로 맨 앞에 단다. O(1)

        다른 리스트에서 떼어 낸 노드도 받는다. 해시맵이 버킷을 늘릴 때
        체인 노드를 새 버킷으로 옮기는 데 쓴다.
        """
        if node.prev is not None or node.next is not None:
            raise ValueError("node is still linked")
        return self._link_after(self._head, node)

    def last_node(self):
        """맨 뒤 노드를 꺼내지 않고 돌려준다. 비어 있으면 None."""
        return self._tail.prev if self._size else None

    def nodes(self):
        """앞에서 뒤로 노드를 차례로 돌려준다. O(n)"""
        node = self._head.next
        while node is not self._tail:
            following = node.next  # 도는 중에 node가 지워져도 이어 갈 수 있게
            yield node
            node = following

    def _link_after(self, left, node):
        """left 바로 뒤에 node를 끼워 넣는다."""
        right = left.next
        node.prev = left
        node.next = right
        left.next = node
        right.prev = node
        self._size += 1
        return node

    def __len__(self):
        return self._size

    def __iter__(self):
        for node in self.nodes():
            yield node.data
