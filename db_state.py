import threading

class DBState:
    def __init__(self):
        self._dirty = False
        self._lock = threading.Lock()

    def mark_dirty(self):
        with self._lock:
            self._dirty = True

    def is_dirty(self) -> bool:
        with self._lock:
            return self._dirty

    def clear_dirty(self):
        with self._lock:
            self._dirty = False

db_state = DBState()