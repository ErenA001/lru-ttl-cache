"""Hand-written doubly linked list with sentinel (dummy) head and tail nodes.

The list is ordered from the *front* (most recently used) to the *back*
(least recently used). Two sentinel nodes remove every "is this the first /
last element?" special case: a real node always has a real ``prev`` and
``next`` neighbour (possibly a sentinel), so insertion and removal are the same
four pointer assignments regardless of position.
"""

from __future__ import annotations

from typing import Any, Generic, Iterator, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class Node(Generic[K, V]):
    """A single cache entry that is also a node of the linked list.

    ``prev`` / ``next`` are typed as ``Any`` on purpose: they are ``None`` only
    while the node is detached, and are never ``None`` while it is linked.
    """

    __slots__ = ("key", "value", "expires_at", "prev", "next")

    def __init__(self, key: K, value: V, expires_at: float | None = None) -> None:
        self.key = key
        self.value = value
        #: Absolute time (in the cache clock's units) at which the entry
        #: expires, or ``None`` when it never expires.
        self.expires_at = expires_at
        self.prev: Any = None
        self.next: Any = None


class DoublyLinkedList(Generic[K, V]):
    """Doubly linked list offering O(1) push, unlink and move operations."""

    def __init__(self) -> None:
        self._head: Node[Any, Any] = Node(None, None)
        self._tail: Node[Any, Any] = Node(None, None)
        self._link_sentinels()
        self._size = 0

    def _link_sentinels(self) -> None:
        self._head.prev = None
        self._head.next = self._tail
        self._tail.prev = self._head
        self._tail.next = None

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[Node[K, V]]:
        """Iterate from front (most recent) to back (least recent)."""
        node = self._head.next
        while node is not self._tail:
            yield node
            node = node.next

    def push_front(self, node: Node[K, V]) -> None:
        """Insert a detached node right after the head sentinel."""
        if node.prev is not None or node.next is not None:
            raise ValueError("node is already linked")
        first = self._head.next
        node.prev = self._head
        node.next = first
        self._head.next = node
        first.prev = node
        self._size += 1

    def remove(self, node: Node[K, V]) -> None:
        """Unlink ``node`` from the list in O(1)."""
        if node.prev is None or node.next is None:
            raise ValueError("node is not linked")
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None
        self._size -= 1

    def move_to_front(self, node: Node[K, V]) -> None:
        """Mark ``node`` as the most recently used one."""
        if node.prev is self._head:
            return  # already at the front
        self.remove(node)
        self.push_front(node)

    def peek_back(self) -> Node[K, V] | None:
        """Return the least recently used node without removing it."""
        node = self._tail.prev
        return None if node is self._head else node

    def pop_back(self) -> Node[K, V] | None:
        """Remove and return the least recently used node (``None`` if empty)."""
        node = self.peek_back()
        if node is not None:
            self.remove(node)
        return node

    def clear(self) -> None:
        """Drop every node."""
        self._link_sentinels()
        self._size = 0
