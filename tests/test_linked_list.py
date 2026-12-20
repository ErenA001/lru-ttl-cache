import pytest

from lruttl.linked_list import DoublyLinkedList, Node


def keys(lst: DoublyLinkedList) -> list:
    return [n.key for n in lst]


def build(*names: str) -> tuple[DoublyLinkedList, dict[str, Node]]:
    lst: DoublyLinkedList = DoublyLinkedList()
    nodes = {n: Node(n, n.upper()) for n in names}
    for n in names:
        lst.push_front(nodes[n])
    return lst, nodes


def test_push_front_orders_newest_first():
    lst, _ = build("a", "b", "c")
    assert keys(lst) == ["c", "b", "a"]
    assert len(lst) == 3


def test_remove_head_middle_and_tail():
    lst, nodes = build("a", "b", "c", "d")  # d c b a
    lst.remove(nodes["c"])  # middle
    assert keys(lst) == ["d", "b", "a"]
    lst.remove(nodes["d"])  # front
    assert keys(lst) == ["b", "a"]
    lst.remove(nodes["a"])  # back
    assert keys(lst) == ["b"]
    assert len(lst) == 1


def test_move_to_front():
    lst, nodes = build("a", "b", "c")  # c b a
    lst.move_to_front(nodes["a"])
    assert keys(lst) == ["a", "c", "b"]
    lst.move_to_front(nodes["a"])  # already at the front: no-op
    assert keys(lst) == ["a", "c", "b"]


def test_pop_back_returns_least_recent_and_handles_empty():
    lst, _ = build("a", "b")
    assert lst.pop_back().key == "a"
    assert lst.pop_back().key == "b"
    assert lst.pop_back() is None
    assert len(lst) == 0


def test_remove_unlinked_node_raises():
    lst: DoublyLinkedList = DoublyLinkedList()
    with pytest.raises(ValueError):
        lst.remove(Node("x", 1))


def test_push_front_twice_raises():
    lst, nodes = build("a")
    with pytest.raises(ValueError):
        lst.push_front(nodes["a"])


def test_clear_and_reuse():
    lst, _ = build("a", "b")
    lst.clear()
    assert len(lst) == 0 and keys(lst) == []
    lst.push_front(Node("z", 1))
    assert keys(lst) == ["z"]
