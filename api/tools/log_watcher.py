import threading
from api.middleware.logging_manager import logger
from api.model.log_model import LogCache
from api.tools.log_correlator import merge_transactions
from api.tools.log_spool_watcher import watch_access_spool, watch_audit_root
from config import LOGS_PATH


class LogWatcher:
    """Global O(1) log ingestion supervisor running 3 fixed background threads."""

    def __init__(self):
        self.w_threads = []
        self.cache = LogCache()

    def is_running(self) -> bool:
        return any(t.is_alive() for t in self.w_threads)

    def stop(self):
        if not self.w_threads:
            return
        logger.info("[stop watcher] global")
        for t in self.w_threads:
            setattr(t, "active", False)
        self.cache.wake()

        for t in self.w_threads:
            if t.is_alive():
                t.join(timeout=2.0)
        self.w_threads = []

    def start(self):
        logger.info("[start watcher] global")
        self.stop()
        cache = self.cache

        access_watcher = threading.Thread(
            target=watch_access_spool,
            args=(f"{LOGS_PATH}/access", cache),
            name="access-watcher",
            daemon=True,
        )
        audit_watcher = threading.Thread(
            target=watch_audit_root,
            args=(f"{LOGS_PATH}/audit", cache),
            name="audit-watcher",
            daemon=True,
        )
        merge_worker = threading.Thread(
            target=merge_transactions,
            args=("global", cache),
            name="merge-worker",
            daemon=True,
        )

        self.w_threads = [access_watcher, audit_watcher, merge_worker]
        for thread in self.w_threads:
            setattr(thread, "active", True)
            thread.start()
