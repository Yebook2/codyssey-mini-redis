"""이진 탐색 트리 (보너스). 직접 실행하면 예시를 보여 준다."""

from bonus.binary_tree import TreeNode, inorder
from mini_redis.dynamic_array import DynamicArray


class BinarySearchTree:
    """왼쪽은 나보다 작고 오른쪽은 나보다 큰 트리. 중복 값은 넣지 않는다.

    삽입, 탐색, 삭제는 트리 높이만큼 걸린다. 평균 O(log n)이지만
    정렬된 순서로 넣으면 한쪽으로 늘어져 O(n)이 된다.
    """

    def __init__(self):
        self.root = None

    def insert(self, value):
        """넣었으면 True, 이미 있으면 False."""
        parent, node = self._find(value)
        if node is not None:
            return False
        self._attach(parent, value, TreeNode(value))
        return True

    def search(self, value):
        return self._find(value)[1] is not None

    def delete(self, value):
        """지웠으면 True, 없었으면 False."""
        parent, node = self._find(value)
        if node is None:
            return False
        if node.left is not None and node.right is not None:
            # 자식이 둘이면 오른쪽에서 가장 작은 값을 가져오고, 그 노드를 대신 지운다.
            parent, successor = node, node.right
            while successor.left is not None:
                parent, successor = successor, successor.left
            node.value = successor.value
            child = successor.right
            if parent.left is successor:
                parent.left = child
            else:
                parent.right = child
            return True
        # 자식이 하나거나 없으면 그 자식을 부모에 바로 잇는다.
        self._attach(parent, value, node.left if node.left is not None else node.right)
        return True

    def sorted_values(self):
        """중위 순회를 하면 작은 값부터 나온다."""
        return inorder(self.root)

    def range(self, low, high):
        """low 이상 high 이하인 값을 작은 순서로 찾는다. 범위 밖의 가지는 건너뛴다."""
        result = DynamicArray()

        def visit(node):
            if node is None:
                return
            if low < node.value:
                visit(node.left)
            if low <= node.value <= high:
                result.append(node.value)
            if node.value < high:
                visit(node.right)

        visit(self.root)
        return result

    def _find(self, value):
        """(부모, 노드)를 돌려준다. 없으면 노드 자리는 None이고 부모는 들어갈 자리다."""
        parent, node = None, self.root
        while node is not None and node.value != value:
            parent = node
            node = node.left if value < node.value else node.right
        return parent, node

    def _attach(self, parent, value, child):
        """value가 있던(또는 들어갈) 자리에 child를 잇는다."""
        if parent is None:
            self.root = child
        elif value < parent.value:
            parent.left = child
        else:
            parent.right = child


if __name__ == "__main__":
    tree = BinarySearchTree()
    for number in (50, 30, 70, 20, 40, 60, 80):
        tree.insert(number)
    print("넣은 순서: 50 30 70 20 40 60 80")
    print("중위 순회:", *tree.sorted_values())
    print("40 찾기:", tree.search(40), "/ 45 찾기:", tree.search(45))
    print("30~60:", *tree.range(30, 60))
    tree.delete(50)
    print("50 삭제 후:", *tree.sorted_values(), "/ 루트:", tree.root.value)
