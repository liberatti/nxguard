import os
import threading
import time
from typing import Any, Dict, List

import msgpack

from api.middleware.logging_manager import logger
from api.tools.log_parser import parse_access_row, parse_audit_log

_ACCESS_BATCH_SIZE = 500
_AUDIT_BATCH_SIZE = 250
_CORRUPT_FILE_TTL = 5.0
_EMPTY_DIR_TTL = 120.0


def _push_batch(cache, log_type: str, batch: List[Dict[str, Any]]) -> None:
    if not batch:
        return
    dropped = cache.push_many(log_type, batch)
    if dropped > 0:
        logger.warning(f"LogCache overflow ({log_type}): dropped {dropped} oldest records")


def _handle_corrupt_file(
    full_path: str, now: float, failed_since: Dict[str, float]
) -> None:
    first_fail = failed_since.setdefault(full_path, now)
    if now - first_fail > _CORRUPT_FILE_TTL:
        failed_since.pop(full_path, None)
        try:
            os.remove(full_path)
        except OSError:
            pass


def _remove_file_quiet(full_path: str) -> None:
    try:
        os.remove(full_path)
    except OSError:
        pass


def _drain_service_audit_dir(
    svc_dir: str,
    svc_name: str,
    now: float,
    cur_thread: Any,
    failed_since: Dict[str, float],
    batch: List[Dict[str, Any]],
    cache,
) -> bool:
    found_files = False
    for dirpath, _dirnames, filenames in os.walk(svc_dir, topdown=False):
        if not getattr(cur_thread, "active", True):
            break
        for fname in filenames:
            found_files = True
            full_path = os.path.join(dirpath, fname)
            try:
                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
            except OSError:
                continue

            parsed = parse_audit_log(content)
            if parsed:
                items = parsed if isinstance(parsed, list) else [parsed]
                for rec in items:
                    if isinstance(rec, dict):
                        rec["_service_hint"] = svc_name
                batch.extend(items)
                failed_since.pop(full_path, None)
                _remove_file_quiet(full_path)
                if len(batch) >= _AUDIT_BATCH_SIZE:
                    _push_batch(cache, "AUDIT", batch)
                    batch.clear()
            else:
                _handle_corrupt_file(full_path, now, failed_since)

        if dirpath != svc_dir:
            try:
                if not os.listdir(dirpath) and now - os.path.getmtime(dirpath) > _EMPTY_DIR_TTL:
                    os.rmdir(dirpath)
            except OSError:
                pass
    return found_files


def watch_access_spool(dir_path: str, cache) -> None:
    """Continuously ingests atomic MessagePack (.mpk) access spool files from dir_path."""
    cur_thread = threading.current_thread()
    setattr(cur_thread, "active", True)
    logger.info(f"Starting access spool watcher on {dir_path}")
    failed_since: Dict[str, float] = {}

    while getattr(cur_thread, "active", True):
        if not os.path.isdir(dir_path):
            time.sleep(0.5)
            continue

        found_files = False
        try:
            now = time.time()
            with os.scandir(dir_path) as it:
                mpk_files = sorted(
                    entry.path
                    for entry in it
                    if entry.is_file(follow_symlinks=False)
                    and not entry.name.startswith(".")
                    and entry.name.endswith(".mpk")
                )

            for full_path in mpk_files:
                if not getattr(cur_thread, "active", True):
                    break
                found_files = True
                batch: List[Dict[str, Any]] = []
                try:
                    with open(full_path, "rb") as f:
                        unpacker = msgpack.Unpacker(
                            f,
                            raw=False,
                            strict_map_key=False,
                            unicode_errors="replace",
                        )
                        for row in unpacker:
                            parsed = parse_access_row(row)
                            if parsed:
                                batch.append(parsed)
                                if len(batch) >= _ACCESS_BATCH_SIZE:
                                    _push_batch(cache, "ACCESS", batch)
                                    batch.clear()
                    _push_batch(cache, "ACCESS", batch)
                    failed_since.pop(full_path, None)
                    _remove_file_quiet(full_path)
                except Exception as e:
                    logger.error(f"Error reading access spool file {full_path}: {e}")
                    _handle_corrupt_file(full_path, now, failed_since)
        except Exception as e:
            logger.error(f"Access spool watcher exception on {dir_path}: {e}")

        time.sleep(0.02 if found_files else 0.4)

    logger.info(f"Access spool watcher on {dir_path} stopped")


def watch_audit_root(root_dir: str, cache) -> None:
    """Continuously ingests ModSecurity Concurrent JSON audit files across all service subdirectories."""
    cur_thread = threading.current_thread()
    setattr(cur_thread, "active", True)
    logger.info(f"Starting concurrent audit root watcher on {root_dir}")
    failed_since: Dict[str, float] = {}

    while getattr(cur_thread, "active", True):
        if not os.path.isdir(root_dir):
            time.sleep(0.5)
            continue

        found_files = False
        batch: List[Dict[str, Any]] = []
        try:
            now = time.time()
            with os.scandir(root_dir) as root_entries:
                svc_entries = [
                    entry for entry in root_entries
                    if entry.is_dir(follow_symlinks=False)
                ]

            for svc_entry in svc_entries:
                if not getattr(cur_thread, "active", True):
                    break
                try:
                    with os.scandir(svc_entry.path) as it:
                        if next(it, None) is None:
                            continue
                except OSError:
                    continue

                if _drain_service_audit_dir(
                    svc_entry.path,
                    svc_entry.name,
                    now,
                    cur_thread,
                    failed_since,
                    batch,
                    cache,
                ):
                    found_files = True

            _push_batch(cache, "AUDIT", batch)
        except Exception as e:
            logger.error(f"Concurrent audit root watcher exception on {root_dir}: {e}")

        time.sleep(0.02 if found_files else 0.5)

    logger.info(f"Concurrent audit root watcher on {root_dir} stopped")
