---
name: waf-benchmark
description: Use when asked to run the GoTestWAF and Locust benchmarks and refresh the benchmark results in README.md and the GitHub Pages documentation.
---

# WAF benchmark and documentation refresh

Run GoTestWAF and Locust against the local stack, then update `README.md` and
`.github/pages`. Only report numbers that were actually measured.

## Fixed sensor configuration

The GoTestWAF results are published for this configuration. Do not change it, and
write it next to every GoTestWAF result:

- ModSecurity Paranoia Level `3`
- Inbound anomaly score `5`
- Outbound anomaly score `5`

## Rules

- Run the tests one at a time. Never run anything else (builds, image generation,
  other load) while Locust runs; it distorts latency.
- Do not publish numbers you have not checked (see "Sanity checks").
- Write reports and logs to a scratch directory outside the repository.
- Keep each file's line endings (`.github/pages` Markdown uses CRLF).
- `README.md` and the Pages must show the same numbers. Keep English and
  Portuguese pages synchronized.

## Steps

### 1. Prepare

1. Confirm the stack is up: `docker compose ps` (`main`, `ipxa`, `test-perf-1`,
   `test-perf-2`). Start it with `docker compose up -d` if needed.
2. Confirm the sensor uses the fixed configuration above.
3. Activate the Python environment that has Locust installed
   (`source /home/liberatti/workspace/.venv/bin/activate`).

### 2. GoTestWAF

```bash
docker run --rm --shm-size=2g --add-host localhost:host-gateway \
  -v "$SCRATCH:/app/reports" wallarm/gotestwaf \
  --addDebugHeader --url=http://localhost/test-perf/ \
  --blockStatusCodes=403 --reportFormat=html --noEmailReport --nonBlockedAsPassed
```

`$SCRATCH` is a directory outside the repository. From the console summary and the
HTML report, collect:

- Overall score and grade, API Security, Application Security (score and grade).
- True-positive percentage (attacks blocked) and true-negative percentage
  (legitimate requests passed).
- Total sent, blocked, passed, unresolved, and failed requests.
- The "Benchmarks against other solutions" rows (ModSecurity PARANOIA 1 to 4 and
  Wallarm). Extract them from the HTML (`Benchmarks against other solutions`
  section) instead of copying old values.

### 3. Locust

Run only `test-perf`, for 1 minute (use `-t 10m` for a publishable run):

```bash
NXG_TARGET_PROFILES=test-perf NXG_UPDATE_DOCS=1 \
nice -n 10 taskset -c 4-5 locust -f tests/locust_attack.py \
  --processes 2 --headless -u 100 -r 40 -t 1m --reset-stats --only-summary
```

With `NXG_UPDATE_DOCS=1` the script updates `README.md`,
`.github/pages/docs/public/assets/locust_attack_benchmark.svg`, and the Locust
results table in `.github/pages/docs/guide/benchmarks.md` and
`.github/pages/docs/pt/guide/benchmarks.md`. Use `NXG_UPDATE_DOCS=0` first when the
result looks wrong, and rerun after fixing the cause.

### 4. Sanity checks (before publishing)

Stop and report instead of updating the documentation when any of these holds:

- NXGuard legitimate pass rate below `95%` in Locust, or a `Max` latency above
  `1000 ms`. Report it with the cause if known (Paranoia Level 3 produces false
  positives; say so rather than hiding it).
- Direct NGINX shows blocked attacks or legitimate failures.
- Totals do not add up, or any request failed (`Failed` greater than `0`).
- Results differ strongly from the previous run with the same configuration. Rerun
  once, then report both results.

### 5. Update the documentation

Locust updates its own sections. Update GoTestWAF by hand:

1. **`README.md`**, section "Validated WAF Efficacy": request count, fixed
   configuration (PL3, inbound `5`, outbound `5`), overall score and grade, API
   Security, Application Security, attacks blocked and legitimate passed.
2. **`.github/pages/docs/guide/benchmarks.md`** and
   **`.github/pages/docs/pt/guide/benchmarks.md`**: the GoTestWAF results table
   (configuration, overall, API Security, Application Security, requests, date) and
   the `inspection` profile (`inbound: 5`, `outbound: 5`, `level: 3`).
3. **`.github/pages/docs/public/assets/benchmarks.png`** (741x412 layout, drawn at 2x
   with Pillow and the Noto Sans fonts): table "Benchmarks against other solutions"
   with the reference rows from the report and a last row named
   `NXGuard (PL3, in=5, out=5)` with the new grades and percentages. Headless Chrome
   may hang in this environment; check the result visually.
4. Keep the GoTestWAF reproduce command in the Pages pointing to
   `http://localhost/test-perf/`.

### 6. Review

- `git diff --stat` shows only benchmark-related files. Do not touch unrelated
  modified files (for example `data/init-data.json`, `tests/test-waf.http`,
  `init-with-sample.json`).
- README and both Pages show identical numbers, and the image matches the tables.
- The final answer lists the measured results, anything that looks suspicious, and
  every check that was not performed.
