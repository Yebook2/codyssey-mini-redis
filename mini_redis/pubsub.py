"""Pub/Sub (보너스).

CLI 하나로 동작하므로 구독자를 이름으로 구분한다. 발행한 메시지는 구독자마다
따로 있는 큐에 쌓이고, 큐는 이중 연결 리스트를 그대로 쓴다.
"""

from .doubly_linked_list import DoublyLinkedList
from .hash_map import HashMap


class Message:
    """큐에 쌓이는 메시지 하나."""

    __slots__ = ("channel", "text")

    def __init__(self, channel, text):
        self.channel = channel
        self.text = text


class PubSub:
    """채널별 구독자와 구독자별 메시지 큐를 관리한다."""

    MAX_QUEUE = 1000  # 읽지 않는 구독자 때문에 메모리가 계속 늘지 않게

    def __init__(self):
        self._channels = HashMap()  # 채널 -> (구독자 이름 -> True)
        self._queues = HashMap()  # 구독자 이름 -> 메시지 큐

    def subscribe(self, channel, subscriber):
        """채널을 구독하고, 그 채널의 구독자 수를 돌려준다."""
        members = self._channels.get(channel)
        if members is None:
            members = HashMap()
            self._channels.put(channel, members)
        members.put(subscriber, True)
        if not self._queues.contains(subscriber):
            self._queues.put(subscriber, DoublyLinkedList())
        return members.size()

    def publish(self, channel, text):
        """구독자 모두의 큐에 넣고, 받은 구독자 수를 돌려준다."""
        members = self._channels.get(channel)
        if members is None:
            return 0
        for name in members.keys():
            queue = self._queues.get(name)
            if len(queue) == self.MAX_QUEUE:
                queue.remove_front()
            queue.insert_back(Message(channel, text))
        return members.size()

    def next_message(self, subscriber):
        """가장 먼저 온 메시지를 하나 꺼낸다. 없으면 None."""
        queue = self._queues.get(subscriber)
        return None if queue is None else queue.remove_front()
