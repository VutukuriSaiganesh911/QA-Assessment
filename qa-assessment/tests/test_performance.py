"""
Task 4 — Performance Testing (httpbin)
Uses concurrent threads to simulate multiple users hitting the delay endpoint.
Measures: response time, failure rate, throughput.
Note: For full k6 load testing, see k6/perf_test.js
"""
import pytest
import time
import logging
import statistics
import concurrent.futures
import requests

logger = logging.getLogger("PerformanceTest")

HTTPBIN_DELAY_URL = "https://httpbin.org/delay/3"
HTTPBIN_STATUS_URL = "https://httpbin.org/status/{}"


def hit_endpoint(url: str, timeout: int = 10) -> dict:
    """Single request worker — returns timing and status info."""
    start = time.time()
    try:
        resp = requests.get(url, timeout=timeout)
        elapsed = time.time() - start
        return {
            "status": resp.status_code,
            "elapsed": elapsed,
            "success": resp.status_code == 200,
            "error": None
        }
    except requests.exceptions.Timeout:
        return {"status": None, "elapsed": timeout, "success": False, "error": "Timeout"}
    except Exception as e:
        return {"status": None, "elapsed": time.time() - start, "success": False, "error": str(e)}


def run_concurrent(url: str, num_users: int, timeout: int = 10) -> list:
    """Fires num_users concurrent requests and collects results."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=num_users) as executor:
        futures = [executor.submit(hit_endpoint, url, timeout) for _ in range(num_users)]
        return [f.result() for f in concurrent.futures.as_completed(futures)]


def print_report(label: str, results: list):
    times      = [r["elapsed"] for r in results]
    successes  = [r for r in results if r["success"]]
    failures   = [r for r in results if not r["success"]]
    fail_rate  = len(failures) / len(results) * 100

    p50 = statistics.median(times)
    p95 = sorted(times)[int(len(times) * 0.95)]
    avg = statistics.mean(times)

    logger.info(f"\n{'='*55}")
    logger.info(f"  Performance Report: {label}")
    logger.info(f"{'='*55}")
    logger.info(f"  Total requests : {len(results)}")
    logger.info(f"  Successes      : {len(successes)}")
    logger.info(f"  Failures       : {len(failures)}")
    logger.info(f"  Failure rate   : {fail_rate:.1f}%")
    logger.info(f"  Avg time       : {avg:.2f}s")
    logger.info(f"  p50 time       : {p50:.2f}s")
    logger.info(f"  p95 time       : {p95:.2f}s")
    logger.info(f"  Min time       : {min(times):.2f}s")
    logger.info(f"  Max time       : {max(times):.2f}s")
    if failures:
        for f in failures[:3]:
            logger.warning(f"  FAILURE: {f}")
    logger.info(f"{'='*55}")

    return {"p50": p50, "p95": p95, "avg": avg, "fail_rate": fail_rate, "total": len(results)}


class TestBaselinePerformance:

    def test_TC26_single_user_delay_baseline(self, httpbin):
        """TC26 — Single user baseline: /delay/3 should return in ~3s."""
        start = time.time()
        resp = httpbin.get_delay(3)
        elapsed = time.time() - start

        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
        assert elapsed >= 2.5, f"Delay was shorter than expected: {elapsed:.2f}s"
        assert elapsed <= 8.0, f"Delay way too long: {elapsed:.2f}s"
        logger.info(f"✓ Baseline: {elapsed:.2f}s for /delay/3")

    def test_httpbin_status_codes(self, httpbin):
        """Verify httpbin returns correct status codes for testing."""
        for code in [200, 404, 500]:
            resp = httpbin.get_status(code)
            assert resp.status_code == code, f"Expected {code}, got {resp.status_code}"
        logger.info("✓ httpbin status code simulation works correctly")

    def test_bearer_auth_accepted(self, httpbin):
        """Valid bearer token accepted by httpbin /bearer."""
        resp = httpbin.get_bearer_auth("myvalidtoken123")
        assert resp.status_code == 200
        body = resp.json()
        assert body.get("authenticated") is True
        logger.info("✓ Bearer auth accepted by httpbin")

    def test_bearer_auth_rejected_without_token(self, httpbin):
        """No auth header → httpbin /bearer returns 401."""
        import requests as req
        resp = req.get("https://httpbin.org/bearer", timeout=10)
        assert resp.status_code == 401
        logger.info("✓ Missing token correctly rejected with 401")


class TestConcurrentUsers:

    @pytest.mark.slow
    def test_TC27_10_concurrent_users(self):
        """
        TC27 (lite) — 10 concurrent users hitting /delay/1.
        Using /delay/1 instead of /delay/3 to keep CI fast.
        Full 50-user test: see k6/perf_test.js
        """
        num_users = 10
        logger.info(f"\nRunning {num_users} concurrent users against /delay/1...")
        results = run_concurrent("https://httpbin.org/delay/1", num_users, timeout=15)
        stats = print_report(f"{num_users} concurrent users / delay=1s", results)

        assert stats["fail_rate"] < 20.0, (
            f"Failure rate too high: {stats['fail_rate']:.1f}% (threshold: 20%)"
        )
        assert stats["p95"] < 15.0, f"p95 too high: {stats['p95']:.2f}s"
        logger.info(f"✓ {num_users} concurrent users — p95={stats['p95']:.2f}s, fail_rate={stats['fail_rate']:.1f}%")

    @pytest.mark.slow
    def test_TC28_compare_10_vs_20_users(self):
        """
        TC28 — Compare load at 10 vs 20 users to see degradation.
        Documents where bottlenecks appear as load increases.
        """
        logger.info("Running load comparison: 10 vs 20 users...")

        results_10 = run_concurrent("https://httpbin.org/delay/1", 10, timeout=15)
        stats_10   = print_report("10 users", results_10)

        results_20 = run_concurrent("https://httpbin.org/delay/1", 20, timeout=15)
        stats_20   = print_report("20 users", results_20)

        logger.info(f"\n📊 Degradation Analysis:")
        logger.info(f"  p95 at 10 users: {stats_10['p95']:.2f}s")
        logger.info(f"  p95 at 20 users: {stats_20['p95']:.2f}s")
        logger.info(f"  Degradation:     {((stats_20['p95'] / stats_10['p95']) - 1) * 100:.0f}% slower")

        # Both should complete under 20s p95
        assert stats_10["p95"] < 20.0, f"10-user p95 too high: {stats_10['p95']:.2f}s"
        assert stats_20["p95"] < 20.0, f"20-user p95 too high: {stats_20['p95']:.2f}s"

    def test_request_reflection_captures_payload(self, httpbin):
        """Verify httpbin /anything reflects request back correctly — useful for debugging."""
        payload = {"userId": 1, "orderId": 101, "action": "test"}
        resp = httpbin.post_anything(payload)
        assert resp.status_code == 200
        body = resp.json()
        assert body["json"]["userId"] == 1
        assert body["json"]["orderId"] == 101
        logger.info("✓ Request reflection confirmed — payload echoed back correctly")
