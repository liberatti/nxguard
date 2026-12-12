import os
import random
from locust import HttpUser, between, events, task
from locust.runners import WorkerRunner

DIRECT_URL = os.getenv("NXG_DIRECT_URL", "http://localhost:5001/ipxa")
NXGUARD_URL = os.getenv("NXG_GATEWAY_URL", "http://localhost:8080/ipxa")
WAIT_MIN = float(os.getenv("NXG_WAIT_MIN", "0.1"))
WAIT_MAX = float(os.getenv("NXG_WAIT_MAX", "0.3"))


class IpxaBenchmarkUser(HttpUser):
    """Compares direct backend latency against NXGuard gateway latency for /ipxa."""

    host = NXGUARD_URL
    wait_time = between(WAIT_MIN, WAIT_MAX)

    @task
    def compare_direct_vs_nxguard(self) -> None:
        targets = [
            ("direct:/ipxa", DIRECT_URL),
            ("nxguard:/ipxa", NXGUARD_URL),
        ]
        # Randomize request order per iteration to avoid connection/cache ordering bias
        random.shuffle(targets)

        for metric_name, url in targets:
            with self.client.get(url, name=metric_name, catch_response=True) as resp:
                if resp.status_code >= 400:
                    resp.failure(f"HTTP {resp.status_code}")


@events.quitting.add_listener
def print_nxguard_overhead(environment, **kwargs) -> None:
    """Prints additional latency introduced by NXGuard (nxguard - direct)."""
    if isinstance(environment.runner, WorkerRunner):
        return

    direct = environment.stats.get("direct:/ipxa", "GET")
    nxguard = environment.stats.get("nxguard:/ipxa", "GET")

    if not direct or not nxguard or direct.num_requests == 0 or nxguard.num_requests == 0:
        print("\n[NXGuard Overhead] Insufficient data to compare direct vs nxguard.")
        return

    direct_ok = (1.0 - direct.fail_ratio) * 100.0
    nxguard_ok = (1.0 - nxguard.fail_ratio) * 100.0

    metrics = [
        ("Min", direct.min_response_time or 0.0, nxguard.min_response_time or 0.0),
        ("Avg", direct.avg_response_time, nxguard.avg_response_time),
        ("Median (p50)", direct.median_response_time, nxguard.median_response_time),
        ("p95", direct.get_response_time_percentile(0.95), nxguard.get_response_time_percentile(0.95)),
        ("p99", direct.get_response_time_percentile(0.99), nxguard.get_response_time_percentile(0.99)),
        ("Max", direct.max_response_time, nxguard.max_response_time),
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
