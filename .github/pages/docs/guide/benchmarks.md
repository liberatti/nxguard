---
description: Reproduce GoTestWAF reports, Locust attack load simulations (449 req/s, +12.0 ms p50), CPU isolation tuning, and HTTP/AJP/FastCGI test route validation.
---

# Benchmarks & Validation

NXGuard is continuously validated against multi-vector attack payloads, false-positive suites, protocol compliance routes (`HTTP`, `AJP/1.3`, and `FASTCGI`), and high-concurrency load simulations.

---

## GoTestWAF Evaluation Report

Validate WAF detection efficacy and false-positive behavior against a running gateway instance using **GoTestWAF**:

![GoTestWAF Evaluation Report](/assets/benchmarks.png)

| Metric | Result |
|---|---|
| **Configuration** | ModSecurity Paranoia Level `3` · inbound score `5` · outbound score `5` |
| **Overall score** | `71.5%` (`C-`) |
| **API Security** | `92.9%` (`A-`) |
| **Application Security** | `50.0%` (`F`): `67.5%` attacks blocked, `32.6%` legitimate requests passed |
| **Requests** | `816` sent: `554` blocked, `262` passed, `0` unresolved or failed |

Run on `2026-12-24` against `http://localhost/test-perf/` with `--blockStatusCodes=403 --nonBlockedAsPassed`. The other rows in the image are reference results published by GoTestWAF.

### Reproduce Locally

```bash
docker run --rm \
  --shm-size=2g \
  --add-host localhost:host-gateway \
  -v "${PWD}:/app/reports" \
  wallarm/gotestwaf \
  --addDebugHeader \
  --url=http://localhost/test-perf/ \
  --blockStatusCodes=403 \
  --reportFormat=html \
  --noEmailReport \
  --nonBlockedAsPassed
```

To execute only the false-positive test suite, append `--testSet=false-pos`.

### Baseline Inspection Profile

The evaluation above uses the following reference sensor scoring profile:

```yaml
inspection:
  score:
    inbound: 5
    outbound: 5
  level: 3
```

---

## Attack Load Simulation with Locust

Simulate sustained mixed traffic (legitimate requests alongside OWASP CRS / GoTestWAF attack payloads) against both direct `test-perf` NGINX (`http://localhost:8081/test-perf,http://localhost:8082/test-perf`) and NXGuard (`http://localhost/test-perf`) using `tests/locust_attack.py`.

![Locust Attack Load Simulation Benchmark](/assets/locust_attack_benchmark.svg)

| Metric | Result |
|---|---|
| **Throughput** | `449 req/s` (`100` concurrent users) |
| **Gateway Sizing** | `6` workers · `4096M` memory |
| **Blocked Attack Traffic** | `94.9%` (`7,617` requests) vs `0.0%` (`0`) direct |
| **Median Latency Overhead** | `+12.0 ms p50` |

### Run the Load Simulation

```bash
# Install Locust
pip install locust

# Attack load & latency simulation (100 concurrent users, 40/s ramp-up, 10 minutes)
nice -n 10 taskset -c 4-5 locust -f tests/locust_attack.py \
  --processes 2 \
  --headless \
  -u 100 -r 40 -t 10m \
  --reset-stats --only-summary
```

> [!TIP]
> **CPU Isolation & Latency Methodology:** When running Locust and Docker on the same Linux host, `docker-compose.yml` pins `main` to `cpuset: "0-3"` (matching `NGINX_WORKER_PROCESSES=4`) and mounts `/opt/nxguard/temp` and `/opt/nxguard/logs` on `tmpfs`, while ModSecurity runs with `SecAuditLogType Concurrent` to prevent serial audit-log lock contention under high block rates. Pairing `taskset -c 4-5` + `nice -n 10` keeps Locust off NGINX/ModSecurity worker cores, `--processes 2` avoids saturating a single `gevent` loop, and `--only-summary` removes periodic terminal overhead. Adjust CPU core ranges according to `nproc` on your machine.

### Locust Configuration Variables

When the test stops, Locust prints a side-by-side Direct NGINX vs NXGuard summary (`Min`, `Avg`, `p50`, `p95`, `p99`, `Max`, blocked attacks, and legitimate pass rate).

| Variable | Default | Description |
|---|---|---|
| `NXG_DIRECT_URL` | `http://localhost:8081/test-perf,http://localhost:8082/test-perf` | Direct NGINX backend URL(s), comma-separated for multi-replica targets |
| `NXG_GATEWAY_URL` | `http://localhost/test-perf` | NXGuard-proxied URL (`NXG_ATTACK_URL` accepted as legacy alias) |
| `NXG_ATTACK_RATIO` | `0.30` | Share of requests carrying attack payloads (`0.0`–`1.0`) |
| `NXG_BLOCK_CODES` | `403` | Comma-separated HTTP status codes counted as blocked |
| `NXG_WAIT_MIN` | `0.10` | Minimum wait time between requests (seconds) |
| `NXG_WAIT_MAX` | `0.30` | Maximum wait time between requests (seconds) |
| `NXG_IP_POOL_SIZE` | `200` | Simulated client/attacker IPs via `X-Forwarded-For` (`0` disables) |
| `NXG_GOTESTWAF_DIR` | *(empty)* | Optional directory containing GoTestWAF `.yml`/`.yaml` testcases to include |
| `NXG_UPDATE_DOCS` | `1` | Automatically refresh docs benchmark artifacts on exit (`0` disables) |
| `NXG_BENCH_WORKERS` | *(from `docker-compose.yml`)* | Override the NGINX worker count recorded in generated benchmark docs |
| `NXG_BENCH_MEMORY` | *(from `docker-compose.yml`)* | Override the container memory limit recorded in generated benchmark docs |

---

## Protocol & Route Validation (`test-*`)

The local `docker-compose.yml` stack ships three test backends mapped under the `local-dev` service so you can validate HTTP, AJP, and FastCGI proxying end-to-end:

| Route | Protocol | Direct Backend | Via NXGuard Gateway |
|---|---|---|---|
| `test-perf` | `HTTP` | `http://localhost:8081/test-perf`, `http://localhost:8082/test-perf` (`2`x `nginx:alpine`) | `http://localhost/test-perf` |
| `test-ajp` | `AJP/1.3` | `http://localhost:8089/test-ajp/` (HTTP) / `ajp://localhost:8009` (Tomcat 9) | `http://localhost/test-ajp/` |
| `test-fastcgi` | `FASTCGI` | `fastcgi://localhost:9000` (PHP-FPM 8.3) | `http://localhost/test-fastcgi/` |

::: code-group

```bash [HTTP (test-perf)]
curl -i http://localhost/test-perf
```

```bash [AJP (test-ajp)]
# Returns JSON diagnostics + Set-Cookie: JSESSIONID
curl -i http://localhost/test-ajp/
curl -i -X POST http://localhost/test-ajp/ -d "hello=ajp"
curl -i -X PATCH http://localhost/test-ajp/
```

```bash [FastCGI (test-fastcgi)]
# Returns JSON diagnostics + Set-Cookie: PHPSESSID
curl -i http://localhost/test-fastcgi/
curl -i -X POST http://localhost/test-fastcgi/ -H "Content-Type: application/json" -d '{"hello":"fastcgi"}'
curl -i -X PATCH http://localhost/test-fastcgi/ -H "Content-Type: application/json" -d '{"hello":"patch"}'
```

:::
