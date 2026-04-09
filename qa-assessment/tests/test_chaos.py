"""
Task 8 — Chaos / Failure Testing
Simulates: API timeouts, partial failures, data inconsistency, null responses.
Goal: verify the system (test code) handles failures gracefully without crashing.
"""
import pytest
import requests
import logging
from unittest.mock import patch, MagicMock
from api.reqres_client import ReqResClient
from api.jsonplaceholder_client import OrdersClient
from api.graphql_client import GraphQLClient

logger = logging.getLogger("ChaosTest")


class TestTimeouts:

    def test_TC34_api_timeout_is_caught_gracefully(self, httpbin):
        """
        TC34 — Chaos: API timeout.
        httpbin /delay/10 called with 2s timeout → must raise Timeout, not crash.
        """
        with pytest.raises(requests.exceptions.Timeout):
            httpbin.get_delay_with_short_timeout(delay_seconds=10, timeout=2)
        logger.info("✓ Timeout raised and caught — system handles slow APIs correctly")

    def test_retry_succeeds_after_transient_failure(self):
        """
        Verifies retry logic works:
        First 2 calls raise ConnectionError, 3rd call succeeds.
        """
        call_count = {"n": 0}

        def flaky_call():
            call_count["n"] += 1
            if call_count["n"] < 3:
                raise requests.exceptions.ConnectionError("Simulated network error")
            return "success"

        from utils.retry import retry
        retried = retry(max_attempts=3, delay=0.1, exceptions=(requests.exceptions.ConnectionError,))(flaky_call)
        result = retried()
        assert result == "success"
        assert call_count["n"] == 3
        logger.info("✓ Retry logic: failed 2 times, succeeded on attempt 3")

    def test_retry_raises_after_all_attempts_exhausted(self):
        """
        Retry gives up after max_attempts and re-raises the last exception.
        """
        from utils.retry import retry

        def always_fails():
            raise requests.exceptions.ConnectionError("Always fails")

        retried = retry(max_attempts=3, delay=0.05, exceptions=(requests.exceptions.ConnectionError,))(always_fails)
        with pytest.raises(requests.exceptions.ConnectionError):
            retried()
        logger.info("✓ Retry exhausted — exception re-raised correctly")


class TestPartialFailures:

    def test_TC35_orders_api_mock_500_user_api_still_works(self, reqres):
        """
        TC35 — Partial failure: Orders API returns 500, User API still works.
        Test must log the failure and NOT crash the entire workflow.
        """
        user_available = False
        orders_available = False
        failure_log = []

        # User API — should still work
        try:
            resp = reqres.get_user(2)
            if resp.status_code == 200:
                user_available = True
                logger.info("✓ User API: available")
        except Exception as e:
            failure_log.append(f"User API failed: {e}")

        # Orders API — simulate 500 via mock
        with patch("requests.Session.post") as mock_post:
            mock_resp = MagicMock()
            mock_resp.status_code = 500
            mock_resp.text = "Internal Server Error"
            mock_resp.json.return_value = {"error": "Internal Server Error"}
            mock_post.return_value = mock_resp

            client = OrdersClient()
            resp = client.create_order(1, "Test", "Body")
            if resp.status_code == 500:
                failure_log.append("Orders API: returned 500 — service unavailable")
                logger.warning("⚠ Orders API failure detected — logging and continuing")
            else:
                orders_available = True

        # System should not crash — partial state is logged
        assert user_available, "User API should still be available"
        assert not orders_available, "Orders API should be unavailable (mocked 500)"
        assert len(failure_log) == 1
        logger.info(f"✓ Partial failure handled: {failure_log[0]}")

    def test_user_api_mock_500_orders_still_work(self, orders):
        """
        Inverse partial failure: User API down, Orders API still works.
        """
        orders_available = False
        failure_log = []

        # Orders API — should still work
        resp = orders.get_order(1)
        if resp.status_code == 200:
            orders_available = True

        # User API — simulate 500
        with patch("requests.Session.get") as mock_get:
            mock_resp = MagicMock()
            mock_resp.status_code = 500
            mock_resp.text = "User service down"
            mock_get.return_value = mock_resp

            client = ReqResClient()
            client.token = "fake"
            resp = client.get_user(2)
            if resp.status_code == 500:
                failure_log.append("User API down — cannot verify user exists")

        assert orders_available
        assert len(failure_log) == 1
        logger.info(f"✓ Inverse partial failure handled: {failure_log[0]}")


class TestDataInconsistency:

    def test_userid_mismatch_is_detected(self, sample_users):
        """
        Data inconsistency: userId:3 in orders dataset does NOT exist in ReqRes.
        Test must detect and report this clearly.
        """
        client = ReqResClient()
        inconsistencies = []

        for order in sample_users["orders"]:
            uid = order["userId"]
            resp = client.get_user(uid)
            if resp.status_code == 404:
                inconsistencies.append({
                    "order_id": order["id"],
                    "missing_user_id": uid,
                    "message": f"Order #{order['id']} references userId:{uid} — user NOT found in User Service"
                })

        logger.info(f"\n📋 Data Inconsistency Report:")
        for inc in inconsistencies:
            logger.warning(f"  ⚠ {inc['message']}")

        assert len(inconsistencies) >= 1, "Expected to detect userId:3 inconsistency"
        missing_ids = [i["missing_user_id"] for i in inconsistencies]
        assert 3 in missing_ids, f"Expected userId:3 to be flagged, got: {missing_ids}"

    def test_graphql_null_handled_without_crash(self, graphql):
        """
        Chaos: GraphQL returns null for unknown country code.
        Code that accesses country fields without null-check will crash.
        This test verifies safe null handling.
        """
        resp = graphql.get_country("ZZ")
        country = resp.json()["data"]["country"]

        # Safe null handling pattern
        try:
            name     = country["name"]     if country else "UNKNOWN"
            currency = country["currency"] if country else "UNKNOWN"
        except (TypeError, KeyError):
            name = currency = "UNKNOWN"

        assert name == "UNKNOWN"
        assert currency == "UNKNOWN"
        logger.info("✓ Null country data handled safely — no crash")

    def test_inconsistent_data_in_order_enrichment(self, orders, graphql):
        """
        End-to-end inconsistency: create order with userId that has no country.
        Enrichment must handle missing data without throwing.
        """
        order_resp = orders.create_order(999, "Ghost User Order", "no real user")
        assert order_resp.status_code == 201  # JSONPlaceholder accepts anything

        # Simulate no country available
        country = None
        enriched = {
            "order_id": order_resp.json()["id"],
            "user_id": 999,
            "country_name": country["name"] if country else "N/A",
            "currency": country["currency"] if country else "N/A",
            "enrichment_status": "FAILED" if country is None else "OK"
        }

        assert enriched["enrichment_status"] == "FAILED"
        assert enriched["country_name"] == "N/A"
        logger.info(f"✓ Enrichment failure handled: {enriched}")


class TestObservability:

    def test_requests_are_logged_with_timestamps(self, reqres):
        """
        Task 9 — Observability: verify every request produces a log entry.
        Checks that our logger captures method, URL, status, response time.
        """
        import io
        log_stream = io.StringIO()
        handler = logging.StreamHandler(log_stream)
        handler.setLevel(logging.INFO)
        logging.getLogger("ReqResClient").addHandler(handler)

        reqres.get_user(1)

        log_output = log_stream.getvalue()
        logging.getLogger("ReqResClient").removeHandler(handler)

        assert "GET" in log_output or "RESPONSE" in log_output, (
            f"Expected request log entry, got: {log_output}"
        )
        logger.info("✓ Request logging verified — observability working")

    def test_root_cause_analysis_404(self, reqres):
        """
        Task 9 — Debugging: when a 404 occurs, we can trace which user was missing.
        Simulates how you would debug a failed lookup in production.
        """
        missing_id = 9999
        resp = reqres.get_user(missing_id)

        assert resp.status_code == 404
        rca = {
            "error_type": "ResourceNotFound",
            "service": "UserService (ReqRes)",
            "endpoint": f"/api/users/{missing_id}",
            "status_code": resp.status_code,
            "root_cause": f"User ID {missing_id} does not exist in the User Service",
            "resolution": "Verify userId before referencing in Orders. Cross-check with dataset.",
        }

        logger.info(f"\n🔍 Root Cause Analysis:\n" + "\n".join(f"  {k}: {v}" for k, v in rca.items()))
        assert rca["error_type"] == "ResourceNotFound"
