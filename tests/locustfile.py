import json
import os
import random
import re
from pathlib import Path
from typing import Any
from locust import FastHttpUser, between, events, task
from locust.runners import WorkerRunner

DIRECT_URL_RAW = os.getenv(
    "NXG_DIRECT_URL",
    "http://localhost:8081/perf-test,http://localhost:8082/perf-test",
)
DIRECT_URLS = [u.strip() for u in DIRECT_URL_RAW.split(",") if u.strip()]
NXGUARD_URL = os.getenv("NXG_GATEWAY_URL", "http://localhost:8080/perf-test")
WAIT_MIN = float(os.getenv("NXG_WAIT_MIN", "0.1"))
WAIT_MAX = float(os.getenv("NXG_WAIT_MAX", "0.3"))
IP_POOL_SIZE = int(os.getenv("NXG_IP_POOL_SIZE", "200"))
UPDATE_DOCS = os.getenv("NXG_UPDATE_DOCS", "1").strip().lower() not in (
    "0",
    "false",
    "no",
)

REPO_ROOT = Path(__file__).resolve().parent.parent
COMPOSE_PATH = REPO_ROOT / "docker-compose.yml"
SVG_PATH = REPO_ROOT / ".github/pages/src/assets/locust_benchmark.svg"
README_PATH = REPO_ROOT / "README.md"
PAGES_EN_PATH = REPO_ROOT / ".github/pages/src/assets/i18n/en_US.json"
PAGES_PT_PATH = REPO_ROOT / ".github/pages/src/assets/i18n/pt_BR.json"


def _build_ip_pool(size: int) -> list[str]:
    if size <= 0:
        return []
    return [
        f"10.{(i // 64516) % 255}.{(i // 254) % 254}.{(i % 254) + 1}"
        for i in range(size)
    ]


IP_POOL = _build_ip_pool(IP_POOL_SIZE)


class PerfBenchmarkUser(FastHttpUser):
    """Compares direct backend latency against NXGuard gateway latency for /perf-test."""

    host = NXGUARD_URL
    wait_time = between(WAIT_MIN, WAIT_MAX)

    @task
    def compare_direct_vs_nxguard(self) -> None:
        direct_url = random.choice(DIRECT_URLS)
        targets = [
            ("direct:/perf-test", direct_url),
            ("nxguard:/perf-test", NXGUARD_URL),
        ]
        # Randomize request order per iteration to avoid connection/cache ordering bias
        random.shuffle(targets)

        headers = {"X-Forwarded-For": random.choice(IP_POOL)} if IP_POOL else None

        for metric_name, url in targets:
            with self.client.get(
                url,
                name=metric_name,
                headers=headers,
                catch_response=True,
            ) as resp:
                if resp.status_code >= 400:
                    resp.failure(f"HTTP {resp.status_code}")


def _resolve_user_count(environment: Any) -> int:
    parsed = getattr(environment, "parsed_options", None)
    num_users = getattr(parsed, "num_users", None) if parsed else None
    if isinstance(num_users, int) and num_users > 0:
        return num_users
    runner = getattr(environment, "runner", None)
    target = getattr(runner, "target_user_count", None) if runner else None
    if isinstance(target, int) and target > 0:
        return target
    user_count = getattr(runner, "user_count", 0) if runner else 0
    return int(user_count or 0)


def _format_duration(environment: Any, direct: Any, nxguard: Any) -> str:
    parsed = getattr(environment, "parsed_options", None)
    run_time = getattr(parsed, "run_time", None) if parsed else None
    if isinstance(run_time, str) and run_time.strip():
        return run_time.strip()
    if isinstance(run_time, (int, float)) and run_time > 0:
        secs = int(round(run_time))
    else:
        start_ts = min(
            getattr(direct, "start_time", 0) or 0,
            getattr(nxguard, "start_time", 0) or 0,
        )
        end_ts = max(
            getattr(direct, "last_request_timestamp", 0) or 0,
            getattr(nxguard, "last_request_timestamp", 0) or 0,
        )
        secs = max(1, int(round(end_ts - start_ts))) if end_ts > start_ts else 0

    if secs >= 60 and secs % 60 == 0:
        return f"{secs // 60}m"
    return f"{secs}s" if secs > 0 else "custom"


def _detect_compose_resources(compose_path: Path = COMPOSE_PATH) -> tuple[str, str]:
    workers = os.getenv("NXG_BENCH_WORKERS", "").strip()
    memory = os.getenv("NXG_BENCH_MEMORY", "").strip()
    if (not workers or not memory) and compose_path.exists():
        content = compose_path.read_text(encoding="utf-8")
        main_match = re.search(r"(?m)^  main:\s*\n(.*?)(?=^  \S|\Z)", content, re.DOTALL)
        block = main_match.group(1) if main_match else content
        if not workers:
            w_match = re.search(r"NGINX_WORKER_PROCESSES\s*=\s*([^\s#]+)", block)
            workers = w_match.group(1) if w_match else "4"
        if not memory:
            m_match = re.search(r"(?m)^\s*memory:\s*([^\s#]+)", block)
            memory = m_match.group(1) if m_match else "1536M"
    return workers or "4", memory or "1536M"


def _bar_width(val_ms: float, scale_max: float) -> int:
    if val_ms <= 0 or scale_max <= 0:
        return 4
    return max(4, min(480, int(round((val_ms / scale_max) * 480.0))))


def _render_svg(summary: dict[str, Any]) -> str:
    scale_max = max(summary["nxg_p95"], summary["direct_p95"], 1.0) * 1.15
    d_min_w = _bar_width(summary["direct_min"], scale_max)
    n_min_w = _bar_width(summary["nxg_min"], scale_max)
    d_avg_w = _bar_width(summary["direct_avg"], scale_max)
    n_avg_w = _bar_width(summary["nxg_avg"], scale_max)
    d_p95_w = _bar_width(summary["direct_p95"], scale_max)
    n_p95_w = _bar_width(summary["nxg_p95"], scale_max)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="390" viewBox="0 0 840 390" role="img" aria-label="NXGuard Gateway Load Test — Direct vs NXGuard">
  <defs>
    <style>
      .bg {{ fill: #ffffff; stroke: #e2e8f0; stroke-width: 1.5; }}
      .title {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 17px; font-weight: 700; fill: #0f172a; }}
      .subtitle {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 12px; fill: #64748b; }}
      .card {{ fill: #f8fafc; stroke: #e2e8f0; stroke-width: 1; }}
      .card-label {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 11px; font-weight: 600; fill: #64748b; }}
      .card-value {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 18px; font-weight: 700; fill: #0f172a; }}
      .card-sub {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 10.5px; fill: #64748b; }}
      .row-label {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 13px; font-weight: 700; fill: #0f172a; }}
      .track {{ fill: #f1f5f9; }}
      .bar-direct {{ fill: #94a3b8; }}
      .bar-nxg-min {{ fill: #10b981; }}
      .bar-nxg-avg {{ fill: #3b82f6; }}
      .bar-nxg-p95 {{ fill: #8b5cf6; }}
      .val-text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 12.5px; font-weight: 700; fill: #0f172a; }}
      .note-text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 11.5px; fill: #64748b; }}
      .legend-text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 11px; fill: #475569; }}
      .footer {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 10.5px; fill: #94a3b8; }}
    </style>
  </defs>

  <rect x="1" y="1" width="838" height="388" rx="12" class="bg"/>

  <!-- Header -->
  <text x="24" y="34" class="title">NXGuard Gateway Load Test — GET /perf-test (Direct vs NXGuard)</text>
  <text x="24" y="54" class="subtitle">{summary["users"]} concurrent clients · {summary["total_reqs"]:,} total requests ({summary["direct_reqs"]:,} direct / {summary["nxg_reqs"]:,} proxied) · {summary["duration"]}</text>

  <!-- 4 KPI Cards -->
  <!-- Card 1: Throughput -->
  <rect x="24" y="72" width="186" height="68" rx="8" class="card"/>
  <rect x="24" y="72" width="4" height="68" rx="2" fill="#2563eb"/>
  <text x="38" y="92" class="card-label">Throughput</text>
  <text x="38" y="115" class="card-value">{summary["nxg_rps"]:.2f} req/s</text>
  <text x="38" y="131" class="card-sub">Aggregated: {summary["agg_rps"]:.2f} req/s</text>

  <!-- Card 2: Avg Latency -->
  <rect x="224" y="72" width="186" height="68" rx="8" class="card"/>
  <rect x="224" y="72" width="4" height="68" rx="2" fill="#0ea5e9"/>
  <text x="238" y="92" class="card-label">Avg Latency</text>
  <text x="238" y="115" class="card-value">{summary["nxg_avg"]:.2f} ms</text>
  <text x="238" y="131" class="card-sub">Direct: {summary["direct_avg"]:.2f} ms ({summary["avg_diff"]:+.2f} ms)</text>

  <!-- Card 3: p95 Latency -->
  <rect x="424" y="72" width="186" height="68" rx="8" class="card"/>
  <rect x="424" y="72" width="4" height="68" rx="2" fill="#8b5cf6"/>
  <text x="438" y="92" class="card-label">p95 Latency</text>
  <text x="438" y="115" class="card-value">{summary["nxg_p95"]:.2f} ms</text>
  <text x="438" y="131" class="card-sub">Direct: {summary["direct_p95"]:.2f} ms ({summary["p95_diff"]:+.2f} ms)</text>

  <!-- Card 4: Success Rate -->
  <rect x="624" y="72" width="192" height="68" rx="8" class="card"/>
  <rect x="624" y="72" width="4" height="68" rx="2" fill="#10b981"/>
  <text x="638" y="92" class="card-label">Success Rate</text>
  <text x="638" y="115" class="card-value">{summary["nxg_ok_pct"]:.2f}% ({summary["nxg_ok_count"]:,})</text>
  <text x="638" y="131" class="card-sub">{summary["nxg_fails"]:,} failed requests</text>

  <!-- Legend -->
  <rect x="24" y="158" width="10" height="10" rx="2" class="bar-direct"/>
  <text x="39" y="167" class="legend-text">Direct (:8081-8082)</text>
  <rect x="166" y="158" width="10" height="10" rx="2" fill="#2563eb"/>
  <text x="181" y="167" class="legend-text">Through NXGuard (:8080)</text>

  <!-- Latency Bars -->
  <!-- Row 1: Min -->
  <text x="24" y="205" class="row-label">Min</text>
  <rect x="108" y="185" width="480" height="12" rx="6" class="track"/>
  <rect x="108" y="185" width="{d_min_w}" height="12" rx="6" class="bar-direct"/>
  <rect x="108" y="201" width="480" height="14" rx="7" class="track"/>
  <rect x="108" y="201" width="{n_min_w}" height="14" rx="7" class="bar-nxg-min"/>
  <text x="604" y="205" class="val-text">{summary["nxg_min"]:.2f} ms</text>
  <text x="676" y="205" class="note-text">Direct {summary["direct_min"]:.2f} ms ({summary["min_diff"]:+.2f} ms)</text>

  <!-- Row 2: Avg -->
  <text x="24" y="260" class="row-label">Avg</text>
  <rect x="108" y="240" width="480" height="12" rx="6" class="track"/>
  <rect x="108" y="240" width="{d_avg_w}" height="12" rx="6" class="bar-direct"/>
  <rect x="108" y="256" width="480" height="14" rx="7" class="track"/>
  <rect x="108" y="256" width="{n_avg_w}" height="14" rx="7" class="bar-nxg-avg"/>
  <text x="604" y="260" class="val-text">{summary["nxg_avg"]:.2f} ms</text>
  <text x="676" y="260" class="note-text">Direct {summary["direct_avg"]:.2f} ms ({summary["avg_diff"]:+.2f} ms)</text>

  <!-- Row 3: p95 -->
  <text x="24" y="315" class="row-label">p95</text>
  <rect x="108" y="295" width="480" height="12" rx="6" class="track"/>
  <rect x="108" y="295" width="{d_p95_w}" height="12" rx="6" class="bar-direct"/>
  <rect x="108" y="311" width="480" height="14" rx="7" class="track"/>
  <rect x="108" y="311" width="{n_p95_w}" height="14" rx="7" class="bar-nxg-p95"/>
  <text x="604" y="315" class="val-text">{summary["nxg_p95"]:.2f} ms</text>
  <text x="676" y="315" class="note-text">Direct {summary["direct_p95"]:.2f} ms ({summary["p95_diff"]:+.2f} ms)</text>

  <!-- Footer -->
  <text x="816" y="368" text-anchor="end" class="footer">Generated from Locust benchmark (tests/locustfile.py) · {summary["workers"]} NGINX workers · {summary["memory"]} RAM limit</text>
</svg>
"""


def _update_readme(summary: dict[str, Any], readme_path: Path = README_PATH) -> bool:
    if not readme_path.exists():
        return False

    content = readme_path.read_text(encoding="utf-8")
    new_section = (
        "### Gateway Performance & Latency Overhead\n"
        f"Tested with **{summary['users']} simultaneous users** over {summary['duration']} on "
        f"**{summary['workers']} NGINX workers** (`{summary['memory']}` RAM limit, "
        f"`tests/locustfile.py`, {summary['total_reqs']:,} total requests): "
        f"**{summary['nxg_rps']:.2f} req/s** proxied throughput "
        f"(`{summary['agg_rps']:.2f} req/s` aggregated), "
        f"**{summary['p50_diff']:+.2f} ms** median (p50) / "
        f"**{summary['avg_diff']:+.2f} ms** average WAF overhead, and "
        f"**{summary['nxg_ok_pct']:.2f}% success rate**.\n\n"
        "![NXGuard Gateway Load Test](.github/pages/src/assets/locust_benchmark.svg)\n\n"
        f"* **Environment:** `{summary['workers']} NGINX workers` with `{summary['memory']}` "
        "container memory limit (`docker-compose.yml`).\n"
        f"* **Throughput (`req/s`):** Proxied requests handled per second through NXGuard "
        f"(`{summary['nxg_rps']:.2f} req/s`) alongside direct baseline (`{summary['direct_rps']:.2f} req/s`).\n"
        f"* **Min / Avg:** Fastest (`{summary['nxg_min']:.2f} ms` vs `{summary['direct_min']:.2f} ms` direct) "
        f"and overall average response time (`{summary['nxg_avg']:.2f} ms` vs `{summary['direct_avg']:.2f} ms` direct).\n"
        f"* **p95 Latency:** Response time under which `95%` of all requests finish "
        f"(`{summary['nxg_p95']:.2f} ms` vs `{summary['direct_p95']:.2f} ms` direct).\n"
        f"* **Success Rate:** `{summary['nxg_ok_pct']:.2f}%` of requests completed without errors "
        f"(`{summary['nxg_ok_count']:,} / {summary['nxg_reqs']:,}` proxied)."
    )

    pattern = re.compile(
        r"### Gateway Performance & Latency Overhead\n.*?\* \*\*Success Rate:\*\*[^\n]*",
        re.DOTALL,
    )
    updated, count = pattern.subn(new_section, content, count=1)
    if count == 0:
        return False
    readme_path.write_text(updated, encoding="utf-8")
    return True


def _update_pages_i18n(
    summary: dict[str, Any],
    en_path: Path = PAGES_EN_PATH,
    pt_path: Path = PAGES_PT_PATH,
) -> list[Path]:
    p50_int = int(round(summary["p50_diff"]))
    value_str = f"{p50_int:+d} ms p50"
    rps_int = int(round(summary["nxg_rps"]))
    pct_str = "100%" if summary["nxg_fails"] == 0 else f"{summary['nxg_ok_pct']:.2f}%"

    updated_files: list[Path] = []
    targets = [
        (en_path, f"{rps_int} req/s · {pct_str} success · {summary['workers']} workers · {summary['memory']}"),
        (pt_path, f"{rps_int} req/s · {pct_str} sucesso · {summary['workers']} workers · {summary['memory']}"),
    ]
    for path, caption in targets:
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        latency = data.get("PAGES", {}).get("METRICS", {}).get("LATENCY")
        if isinstance(latency, dict):
            latency["VALUE"] = value_str
            latency["CAPTION"] = caption
            path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            updated_files.append(path)
    return updated_files


def _update_benchmark_artifacts(summary: dict[str, Any]) -> list[str]:
    updated: list[str] = []
    if SVG_PATH.parent.exists():
        SVG_PATH.write_text(_render_svg(summary), encoding="utf-8")
        updated.append(str(SVG_PATH.relative_to(REPO_ROOT)))
    if _update_readme(summary, README_PATH):
        updated.append(str(README_PATH.relative_to(REPO_ROOT)))
    for path in _update_pages_i18n(summary, PAGES_EN_PATH, PAGES_PT_PATH):
        updated.append(str(path.relative_to(REPO_ROOT)))
    return updated


@events.quitting.add_listener
def print_nxguard_overhead(environment, **kwargs) -> None:
    """Prints additional latency introduced by NXGuard and updates docs."""
    if isinstance(environment.runner, WorkerRunner):
        return

    direct = environment.stats.get("direct:/perf-test", "GET")
    nxguard = environment.stats.get("nxguard:/perf-test", "GET")

    if not direct or not nxguard or direct.num_requests == 0 or nxguard.num_requests == 0:
        print("\n[NXGuard Overhead] Insufficient data to compare direct vs nxguard.")
        return

    direct_ok = (1.0 - direct.fail_ratio) * 100.0
    nxguard_ok = (1.0 - nxguard.fail_ratio) * 100.0

    direct_min = direct.min_response_time or 0.0
    nxg_min = nxguard.min_response_time or 0.0
    direct_avg = direct.avg_response_time
    nxg_avg = nxguard.avg_response_time
    direct_p50 = direct.median_response_time
    nxg_p50 = nxguard.median_response_time
    direct_p95 = direct.get_response_time_percentile(0.95)
    nxg_p95 = nxguard.get_response_time_percentile(0.95)
    direct_p99 = direct.get_response_time_percentile(0.99)
    nxg_p99 = nxguard.get_response_time_percentile(0.99)
    direct_max = direct.max_response_time
    nxg_max = nxguard.max_response_time

    metrics = [
        ("Min", direct_min, nxg_min),
        ("Avg", direct_avg, nxg_avg),
        ("Median (p50)", direct_p50, nxg_p50),
        ("p95", direct_p95, nxg_p95),
        ("p99", direct_p99, nxg_p99),
        ("Max", direct_max, nxg_max),
    ]

    print("\n==================== NXGuard Latency Overhead ====================")
    print(
        f"Direct  : {direct.num_requests} reqs | {direct.total_rps:.2f} req/s | "
        f"Success: {direct_ok:.2f}% (failures: {direct.num_failures})"
    )
    print(
        f"NXGuard : {nxguard.num_requests} reqs | {nxguard.total_rps:.2f} req/s | "
        f"Success: {nxguard_ok:.2f}% (failures: {nxguard.num_failures})"
    )
    print("-" * 68)
    print(f"{'Metric':<15} {'Direct (ms)':>12} {'NXGuard (ms)':>13} {'Extra (ms)':>12} {'Extra (%)':>11}")
    print("-" * 68)
    for label, d_val, n_val in metrics:
        diff = n_val - d_val
        pct = (diff / d_val * 100.0) if d_val > 0 else 0.0
        print(f"{label:<15} {d_val:>12.2f} {n_val:>13.2f} {diff:>+12.2f} {pct:>+10.1f}%")
    print("==================================================================\n")

    if UPDATE_DOCS:
        workers, memory = _detect_compose_resources()
        summary = {
            "users": _resolve_user_count(environment) or 100,
            "duration": _format_duration(environment, direct, nxguard),
            "workers": workers,
            "memory": memory,
            "direct_reqs": direct.num_requests,
            "nxg_reqs": nxguard.num_requests,
            "total_reqs": direct.num_requests + nxguard.num_requests,
            "direct_rps": direct.total_rps,
            "nxg_rps": nxguard.total_rps,
            "agg_rps": direct.total_rps + nxguard.total_rps,
            "direct_min": direct_min,
            "nxg_min": nxg_min,
            "min_diff": nxg_min - direct_min,
            "direct_avg": direct_avg,
            "nxg_avg": nxg_avg,
            "avg_diff": nxg_avg - direct_avg,
            "direct_p50": direct_p50,
            "nxg_p50": nxg_p50,
            "p50_diff": nxg_p50 - direct_p50,
            "direct_p95": direct_p95,
            "nxg_p95": nxg_p95,
            "p95_diff": nxg_p95 - direct_p95,
            "nxg_ok_pct": nxguard_ok,
            "nxg_fails": nxguard.num_failures,
            "nxg_ok_count": nxguard.num_requests - nxguard.num_failures,
        }
        updated_files = _update_benchmark_artifacts(summary)
        if updated_files:
            print("[NXGuard Overhead] Updated benchmark files:", ", ".join(updated_files))
