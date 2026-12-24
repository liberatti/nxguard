from collections import deque
import threading
from typing import Any, Dict, List, Optional


class LogCache:
    """Thread-safe bounded FIFO buffer with condition-based wakeup for log ingestion."""

    def __init__(self, maxsize: int = 50000):
        self._maxsize = maxsize
        self._buffers: Dict[str, deque] = {
            "ACCESS": deque(maxlen=maxsize),
            "AUDIT": deque(maxlen=maxsize),
        }
        self.dropped: Dict[str, int] = {"ACCESS": 0, "AUDIT": 0}
        self._cond = threading.Condition()

    def push_many(self, log_type: str, records: List[Any]) -> int:
        """Appends a batch atomically, dropping oldest items when full, and wakes consumers."""
        target = self._buffers.get(log_type)
        if target is None or not records:
            return 0

        with self._cond:
            overflow = len(target) + len(records) - self._maxsize
            dropped = overflow if overflow > 0 else 0
            if dropped:
                self.dropped[log_type] += dropped
            target.extend(records)
            self._cond.notify()
            return dropped

    def drain(self, log_type: str, max_items: int = 2000) -> List[Any]:
        """Removes and returns up to max_items from the requested buffer under a single lock."""
        target = self._buffers.get(log_type)
        if target is None or max_items <= 0:
            return []

        with self._cond:
            if not target:
                return []
            if len(target) <= max_items:
                items = list(target)
                target.clear()
                return items
            return [target.popleft() for _ in range(max_items)]

    def drain_all(self, log_type: str) -> List[Any]:
        """Removes and returns all items from the requested buffer."""
        target = self._buffers.get(log_type)
        if target is None:
            return []

        with self._cond:
            if not target:
                return []
            items = list(target)
            target.clear()
            return items

    def has_data(self) -> bool:
        """Returns True if any buffer currently holds pending records."""
        with self._cond:
            return bool(self._buffers["ACCESS"] or self._buffers["AUDIT"])

    def wait_for_data(self, timeout: Optional[float] = None) -> bool:
        """Blocks until data is available, wake() is called, or timeout expires."""
        with self._cond:
            if self._buffers["ACCESS"] or self._buffers["AUDIT"]:
                return True
            self._cond.wait(timeout=timeout)
            return bool(self._buffers["ACCESS"] or self._buffers["AUDIT"])

    def wake(self) -> None:
        """Wakes all threads blocked in wait_for_data() (e.g. during shutdown)."""
        with self._cond:
            self._cond.notify_all()
