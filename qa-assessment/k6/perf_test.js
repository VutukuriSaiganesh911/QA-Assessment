/**
 * Task 4 — Performance Testing with k6
 * Target: httpbin.org/delay/3 (simulates slow API responses)
 *
 * Scenarios:
 *   1. Baseline:    1 user, 30s
 *   2. Light load:  10 users ramping up
 *   3. Medium load: 50 users
 *   4. Heavy load:  100 users
 *
 * Install k6: https://k6.io/docs/getting-started/installation/
 *
 * Run:
 *   k6 run k6/perf_test.js                          # default (50 users)
 *   k6 run --env SCENARIO=baseline k6/perf_test.js  # baseline
 *   k6 run --env SCENARIO=heavy k6/perf_test.js     # 100 users
 *   k6 run --out json=reports/k6_results.json k6/perf_test.js
 */

import http from "k6/http";
import { check, sleep } from "k6";
import { Rate, Trend, Counter } from "k6/metrics";

// ─── Custom metrics ──────────────────────────────────────────────────────────
const errorRate     = new Rate("error_rate");
const delayTrend    = new Trend("delay_endpoint_duration");
const timeoutCount  = new Counter("timeout_count");

// ─── Thresholds — test FAILS if these are breached ───────────────────────────
export const options = {
    thresholds: {
        http_req_duration:       ["p(95)<8000"],   // 95% of requests under 8s
        http_req_failed:         ["rate<0.05"],    // less than 5% failure rate
        error_rate:              ["rate<0.05"],
    },

    scenarios: {
        // Scenario selected via environment variable — default is medium
        ...((__ENV.SCENARIO || "medium") === "baseline" ? {
            baseline: {
                executor:   "constant-vus",
                vus:        1,
                duration:   "30s",
            }
        } : (__ENV.SCENARIO === "light") ? {
            light_load: {
                executor:       "ramping-vus",
                startVUs:       0,
                stages: [
                    { duration: "10s", target: 10 },
                    { duration: "20s", target: 10 },
                    { duration: "10s", target: 0  },
                ],
            }
        } : (__ENV.SCENARIO === "heavy") ? {
            heavy_load: {
                executor:       "ramping-vus",
                startVUs:       0,
                stages: [
                    { duration: "15s", target: 50  },
                    { duration: "30s", target: 100 },
                    { duration: "15s", target: 0   },
                ],
            }
        } : {
            // Default: medium (50 users) — TC27
            medium_load: {
                executor:       "ramping-vus",
                startVUs:       0,
                stages: [
                    { duration: "10s", target: 10 },   // Ramp up
                    { duration: "20s", target: 50 },   // Hold at 50
                    { duration: "10s", target: 0  },   // Ramp down
                ],
            }
        })
    },
};

// ─── Setup: runs once before the test ────────────────────────────────────────
export function setup() {
    console.log("=".repeat(55));
    console.log("  k6 Performance Test — Distributed System Assessment");
    console.log(`  Scenario: ${__ENV.SCENARIO || "medium (50 users)"}`);
    console.log(`  Target:   httpbin.org/delay/3`);
    console.log("=".repeat(55));
}

// ─── Main test function — runs for each virtual user ─────────────────────────
export default function () {
    const params = {
        timeout: "10s",
        headers: { "Content-Type": "application/json" },
    };

    // ── Test 1: Delay endpoint (core performance test) ────────────────────
    const delayResp = http.get("https://httpbin.org/delay/3", params);
    delayTrend.add(delayResp.timings.duration);

    const delayOk = check(delayResp, {
        "delay: status is 200":         (r) => r.status === 200,
        "delay: responded in < 8000ms": (r) => r.timings.duration < 8000,
        "delay: body is not empty":     (r) => r.body && r.body.length > 0,
    });

    errorRate.add(!delayOk);

    if (delayResp.status === 0) {
        timeoutCount.add(1);
        console.warn(`Timeout! VU=${__VU} iter=${__ITER}`);
    }

    // ── Test 2: Status endpoint (baseline) ───────────────────────────────
    const statusResp = http.get("https://httpbin.org/status/200", params);
    check(statusResp, {
        "status: returns 200": (r) => r.status === 200,
    });

    // ── Test 3: POST /anything (order simulation) ─────────────────────────
    const orderPayload = JSON.stringify({
        userId: Math.floor(Math.random() * 10) + 1,
        title:  `Order #${__VU}-${__ITER}`,
        body:   "Performance test order"
    });

    const orderResp = http.post("https://httpbin.org/anything", orderPayload, {
        headers: { "Content-Type": "application/json" },
        timeout: "10s",
    });

    check(orderResp, {
        "order: POST status is 200":    (r) => r.status === 200,
        "order: json echoed back":      (r) => {
            try {
                const body = JSON.parse(r.body);
                return body.json && body.json.userId !== undefined;
            } catch {
                return false;
            }
        },
    });

    sleep(1); // 1s think time between iterations
}

// ─── Teardown: runs once after test ──────────────────────────────────────────
export function teardown(data) {
    console.log("\n" + "=".repeat(55));
    console.log("  Test complete — check reports/k6_results.json for details");
    console.log("  Key metrics to report:");
    console.log("    http_req_duration{p95}: p95 response time");
    console.log("    http_req_failed:        failure rate");
    console.log("    timeout_count:          number of timeouts");
    console.log("=".repeat(55));
}
