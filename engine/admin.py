"""Engine administration module for testing, applying, reloading, and checking status of Nginx."""

import copy
import datetime
import json
import os
import re
import socket
import subprocess
import time
import psutil
from api.middleware.common_utils import gen_random_string
from api.middleware.logging_manager import logger

import engine.render as c_render
from api.repository.config_repository import ConfigBackupDao, ConfigDao
from api.tools.log_watcher import LogWatcher
from config import BASE_PATH

_LOG_WATCHER = LogWatcher()
_CTL_SOCKET = os.path.join(BASE_PATH, "run", "engine-ctl.sock")


def _run_engine_action(action: str, fallback_cmd: list) -> tuple:
    """Executes an NGINX lifecycle action via engine-ctl socket or directly without sudo."""
    if os.path.exists(_CTL_SOCKET):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(30)
                sock.connect(_CTL_SOCKET)
                sock.sendall(json.dumps({"action": action}).encode("utf-8"))
                chunks = []
                while True:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    chunks.append(chunk)
            resp = json.loads(b"".join(chunks).decode("utf-8", errors="replace"))
            return int(resp.get("returncode", 1)), str(resp.get("stderr") or "")
        except Exception as exc:
            logger.error(f"Engine control socket call ({action}) failed: {exc}")
            return 1, str(exc)

    proc = subprocess.Popen(fallback_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    _, stderr = proc.communicate()
    return proc.returncode, stderr.decode(errors="replace")


def sync_watchers(conf):
    """Starts or stops the global O(1) log watcher based on active services."""
    services = (conf or {}).get("services", [])
    has_active = any(svc.get("active", True) for svc in services)
    if has_active:
        if not _LOG_WATCHER.is_running():
            try:
                _LOG_WATCHER.start()
            except Exception as e:
                logger.error(f"Failed to start global LogWatcher: {e}")
    elif _LOG_WATCHER.is_running():
        try:
            _LOG_WATCHER.stop()
        except Exception as e:
            logger.warning(f"Error stopping global LogWatcher: {e}")


def stop_watchers():
    """Stops the global log watcher."""
    try:
        _LOG_WATCHER.stop()
    except Exception as e:
        logger.warning(f"Error stopping global LogWatcher: {e}")


def _enrich_validation_errors(err_lines: list) -> list:
    """Appends category, rule ID, and failing line context before test files are cleaned."""
    enriched = list(err_lines)
    pattern = re.compile(r"File:\s*(.+?)\.\s*Line:\s*(\d+)\.(?:\s*Column:\s*(\d+)\.)?")
    seen = set()

    for line in err_lines:
        match = pattern.search(line)
        if not match:
            continue
        file_path = match.group(1).strip()
        line_num = int(match.group(2))
        col_num = int(match.group(3)) if match.group(3) else None
        key = (file_path, line_num)
        if key in seen or not os.path.isfile(file_path):
            continue
        seen.add(key)

        try:
            real_file = os.path.realpath(file_path)
            real_base = os.path.realpath(BASE_PATH)
            if not (real_file == real_base or real_file.startswith(real_base + os.sep)):
                continue

            with open(real_file, "r", encoding="utf-8", errors="replace") as f:
                file_lines = f.readlines()

            if line_num < 1 or line_num > len(file_lines):
                continue

            idx = line_num - 1
            failing_line = file_lines[idx].strip()

            category_name = None
            rule_id = None
            for back_idx in range(idx, -1, -1):
                back_line = file_lines[back_idx].strip()
                if rule_id is None:
                    id_match = re.search(r"\bid\s*:\s*(\d+)", back_line)
                    if id_match and (idx - back_idx) <= 20:
                        rule_id = id_match.group(1)
                cat_match = re.match(r"^####\s+(.+?)\s+#{2,}\s*$", back_line)
                if cat_match:
                    category_name = cat_match.group(1).strip()
                    break

            if category_name:
                enriched.append(f"Category: {category_name}")
            if rule_id:
                enriched.append(f"Rule ID: {rule_id}")
            if failing_line:
                if len(failing_line) > 360 and col_num:
                    start = max(0, col_num - 120)
                    end = min(len(failing_line), col_num + 180)
                    prefix = "..." if start > 0 else ""
                    suffix = "..." if end < len(failing_line) else ""
                    snippet = f"{prefix}{failing_line[start:end]}{suffix}"
                elif len(failing_line) > 360:
                    snippet = failing_line[:360] + "..."
                else:
                    snippet = failing_line
                enriched.append(f"Line {line_num}: {snippet}")
        except Exception as exc:
            logger.debug(f"Could not enrich validation error for {file_path}:{line_num}: {exc}")

    return enriched


def validate(conf):
    """Tests the new configuration."""
    test_conf = copy.deepcopy(conf)
    c_render.generate(test_conf, test=True)
    try:
        returncode, stderr_text = _run_engine_action(
            "test",
            [
                f"{BASE_PATH}/nginx/sbin/nginx",
                "-c",
                f"{BASE_PATH}/nginx/conf/tests/nginx.conf",
                "-t",
            ],
        )
        if returncode != 0:
            err_lines = [
                line for line in stderr_text.splitlines() if line.strip()
            ]
            if not err_lines:
                if returncode < 0:
                    err_lines = [
                        f"nginx validation process terminated by signal {-returncode} (possible OOM kill)"
                    ]
                else:
                    err_lines = [f"nginx validation failed with exit code {returncode}"]
            else:
                err_lines = _enrich_validation_errors(err_lines)
            msg = {"status": "error", "message": err_lines}
            logger.error(msg)
            return msg
    finally:
        c_render.clean(test_conf, test=True)

    snapshot = copy.deepcopy(conf)
    snapshot.pop("BASE_PATH", None)
    snapshot.pop("NGINX_DIR", None)

    with ConfigBackupDao() as backup_dao:
        scn = gen_random_string(16)
        backup_dao.persist(
            {
                "scn": scn,
                "created_at": datetime.datetime.now(),
                "data": snapshot,
            }
        )
    return {"status": "ok", "scn": scn}


def apply(scn):
    """Tests the new configuration, and if valid, cleans old files, generates new ones, and reloads Nginx."""
    with ConfigBackupDao() as backup_dao:
        backup = backup_dao.get_by_scn(scn)
        if backup and "data" in backup:
            conf = backup["data"]
            if isinstance(conf, str):
                conf = json.loads(conf)
        else:
            conf = None

    if not conf:
        logger.error(f"Configuration with SCN {scn} not found in ConfigBackupDao.")
        return {"status": "error", "message": f"SCN {scn} not found"}

    conf.setdefault("BASE_PATH", BASE_PATH)
    conf.setdefault("NGINX_DIR", os.path.join(BASE_PATH, "nginx"))

    c_render.clean(conf, test=False)
    c_render.generate(conf)

    restart()
    if is_running():
        with ConfigDao() as config_dao:
            active_config = config_dao.get_active()
            if active_config:
                config_dao.update_by_id(active_config["_id"], {"active_scn": scn})
            else:
                config_dao.persist({"active_scn": scn, "cluster_id": gen_random_string(8)})
        sync_watchers(conf)

    return {"status": "ok", "scn": scn}


def is_running() -> bool:
    """Checks if the Nginx master process is running based on its PID file and process table."""
    pid_file = f"{BASE_PATH}/run/nginx.pid"
    if os.path.exists(pid_file):
        try:
            with open(pid_file, "r") as file:
                content = file.read().strip()
                if content.isdigit():
                    pid = int(content)
                    if pid and psutil.pid_exists(pid):
                        process = psutil.Process(pid)
                        if process.is_running() and "nginx" in process.name().lower():
                            return True
            try:
                os.remove(pid_file)
            except OSError:
                pass
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            try:
                os.remove(pid_file)
            except OSError:
                pass
        except Exception as e:
            logger.warn("Failed to check engine PID file, %s", e)

    try:
        for proc in psutil.process_iter(["name"]):
            try:
                name = proc.info.get("name") or ""
                if "nginx" in name.lower():
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
    except Exception as e:
        logger.warn("Failed to check running processes for engine, %s", e)

    return False


def restart():
    """Reloads Nginx if running, or starts Nginx if stopped."""
    start_cmd = [
        f"{BASE_PATH}/nginx/sbin/nginx",
        "-c",
        f"{BASE_PATH}/nginx/conf/enabled/nginx.conf",
    ]
    reload_cmd = [*start_cmd, "-s", "reload"]

    if is_running():
        logger.info("Nginx is running, reload required")
        rc, stderr_text = _run_engine_action("reload", reload_cmd)
        if rc == 0:
            return
        logger.warn(
            "Nginx reload failed: %s. Attempting clean restart...",
            stderr_text.strip(),
        )
        _run_engine_action("kill", ["pkill", "-9", "nginx"])
        time.sleep(0.5)

    logger.info("Nginx is not running, start required")
    rc, stderr_text = _run_engine_action("start", start_cmd)
    if rc != 0:
        err_msg = stderr_text.strip()
        logger.error("Failed to start Nginx: %s", err_msg)
        if "Address already in use" in err_msg:
            logger.info(
                "Address already in use. Killing rogue nginx processes and retrying..."
            )
            _run_engine_action("kill", ["pkill", "-9", "nginx"])
            time.sleep(0.5)
            retry_rc, retry_err = _run_engine_action("start", start_cmd)
            if retry_rc != 0:
                logger.error("Retry start Nginx failed: %s", retry_err.strip())
