"""이진 트리와 네 가지 순회 (보너스). 직접 실행하면 예시를 보여 준다."""

from mini_redis.doubly_linked_list import DoublyLinkedList
from mini_redis.dynamic_array import DynamicArray


class TreeNode:
    def __init__(self, value):
        self.value = value
        self.left = None
        self.right = None


class BinaryTree:
    """왼쪽부터 차례로 채우는 완전 이진 트리."""

    def __init__(self):
        self.root = None

    def insert(self, value):
        """레벨 순서로 찾은 첫 빈자리에 넣는다. O(n)"""
        node = TreeNode(value)
        if self.root is None:
            self.root = node
            return
        queue = DoublyLinkedList()
        queue.insert_back(self.root)
        while True:
            current = queue.remove_front()
            if current.left is None:
                current.left = node
                return
            if current.right is None:
                current.right = node
                return
            queue.insert_back(current.left)
            queue.insert_back(current.right)


def preorder(root):
    """전위: 나 -> 왼쪽 -> 오른쪽"""
    result = DynamicArray()

    def visit(node):
        if node is not None:
            result.append(node.value)
            visit(node.left)
            visit(node.right)

    visit(root)
    return result


def inorder(root):
    """중위: 왼쪽 -> 나 -> 오른쪽"""
    result = DynamicArray()

    def visit(node):
        if node is not None:
            visit(node.left)
            result.append(node.value)
            visit(node.right)

    visit(root)
    return result


def postorder(root):
    """후위: 왼쪽 -> 오른쪽 -> 나"""
    result = DynamicArray()

    def visit(node):
        if node is not None:
            visit(node.left)
            visit(node.right)
            result.append(node.value)

    visit(root)
    return result


def level_order(root):
    """레벨: 위에서 아래로, 같은 층은 왼쪽부터. 큐를 쓴다."""
    result = DynamicArray()
    queue = DoublyLinkedList()
    if root is not None:
        queue.insert_back(root)
    while len(queue) > 0:
        node = queue.remove_front()
        result.append(node.value)
        if node.left is not None:
            queue.insert_back(node.left)
        if node.right is not None:
            queue.insert_back(node.right)
    return result


if __name__ == "__main__":
    tree = BinaryTree()
    for number in range(1, 8):
        tree.insert(number)
    print("      1")
    print("   2     3")
    print("  4 5   6 7")
    print("전위:", *preorder(tree.root))
    print("중위:", *inorder(tree.root))
    print("후위:", *postorder(tree.root))
    print("레벨:", *level_order(tree.root))
