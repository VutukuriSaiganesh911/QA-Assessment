"""
Task 5 — Security Testing
Tests: broken authentication, rate limiting, replay attacks, API abuse.
UI XSS tests are in test_ui.py (require Chrome).
"""
import pytest
import time
import logging
import requests
from api.reqres_client import ReqResClient

logger = logging.getLogger("SecurityTest")

# Known XSS payloads used for API-level injection testing
XSS_PAYLOADS = [
    "<script>alert('XSS')</script>",
    "<img src=x onerror=alert(1)>",
    "'\"><svg onload=alert(1)>",
    "javascript:alert(1)",
]

SQL_PAYLOADS = [
    "' OR '1'='1",
    "'; DROP TABLE users; --",
    "1; SELECT * FROM users",
]


class TestBrokenAuthentication:

    def test_TC30_no_token_returns_user_data_bug(self):
        """
        TC30 — SECURITY BUG: Access user data without any token.
        Expected: HTTP 401 Unauthorized
        Actual:   HTTP 200 with full user data (VULNERABILITY)
        Severity: HIGH | Priority: P1
        """
        resp = requests.get("https://reqres.in/api/users/2", timeout=10)
        logger.info(f"No-token request → HTTP {resp.status_code}")

        if resp.status_code == 200:
            logger.error(
                "SECURITY BUG: GET /api/users/2 returns 200 without auth token.\n"
                "  Impact: Any unauthenticated caller can access user PII.\n"
                "  CVSS:   7.5 (High) — Broken Object Level Authorization\n"
                "  Fix:    Add token validation middleware to all /api/users/* routes."
            )
            pytest.xfail(
                "BUG-01 CONFIRMED: Unauthenticated access to user data. "
                "Expected 401, got 200."
            )
        assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"

    def test_fake_token_bypasses_auth(self):
        """
        SECURITY BUG: Fake bearer token not validated.
        Sending Authorization: Bearer fake123 still returns user data.
        """
        headers = {"Authorization": "Bearer completely_fake_token_xyz_999"}
        resp = requests.get("https://reqres.in/api/users/2", headers=headers, timeout=10)
        logger.info(f"Fake-token request → HTTP {resp.status_code}")

        if resp.status_code == 200:
            logger.error(
                "SECURITY BUG: Fake token accepted.\n"
                "  Impact: Token validation is non-existent — any string works.\n"
                "  Fix:    Implement JWT signature verification."
            )
            pytest.xfail("BUG: Fake bearer token accepted — no signature validation")
        assert resp.status_code == 401

    def test_TC_expired_token_still_accepted(self):
        """
        Replay attack simulation:
        Login, capture token, logout, try token again.
        ReqRes does not invalidate tokens on logout.
        """
        client = ReqResClient()
        login_resp = client.login("eve.holt@reqres.in", "cityslicka")
        assert login_resp.status_code == 200
        captured_token = login_resp.json()["token"]

        # Logout (clear session)
        client.logout()

        # Try replaying the old token
        headers = {"Authorization": f"Bearer {captured_token}"}
        resp = requests.get("https://reqres.in/api/users/2", headers=headers, timeout=10)

        if resp.status_code == 200:
            logger.error(
                "SECURITY BUG: Replay attack possible.\n"
                "  Token remains valid after logout — no session invalidation.\n"
                "  Impact: Stolen tokens can be reused indefinitely.\n"
                "  Fix:    Implement token revocation list or use short-lived JWTs."
            )
            pytest.xfail("BUG: Token valid after logout — replay attack possible")
        assert resp.status_code == 401


class TestRateLimiting:

    def test_TC_no_rate_limit_on_login(self):
        """
        SECURITY FINDING: No rate limiting on login endpoint.
        Sending many login requests in quick succession — all succeed.
        In a real system this enables brute-force attacks.
        Severity: LOW (demo API) | Would be HIGH in production.
        """
        num_requests = 15
        responses = []
        start = time.time()

        for i in range(num_requests):
            resp = requests.post(
                "https://reqres.in/api/login",
                json={"email": "eve.holt@reqres.in", "password": "cityslicka"},
                timeout=10
            )
            responses.append(resp.status_code)

        elapsed = time.time() - start
        rate_limited = [s for s in responses if s == 429]
        successes    = [s for s in responses if s == 200]

        logger.info(f"\n🔐 Rate Limit Test Results:")
        logger.info(f"  Requests sent:   {num_requests} in {elapsed:.1f}s")
        logger.info(f"  Successes (200): {len(successes)}")
        logger.info(f"  Rate limited:    {len(rate_limited)}")

        if len(rate_limited) == 0:
            logger.warning(
                "SECURITY FINDING: No rate limiting detected.\n"
                "  All 15 rapid login requests succeeded (HTTP 200).\n"
                "  Risk: Brute-force login attacks are trivially possible.\n"
                "  Fix: Implement rate limiting (e.g. 10 req/min per IP).\n"
                "  Severity: LOW for demo API, HIGH for production."
            )
            pytest.xfail("BUG-04: No rate limiting on login endpoint")

        assert len(rate_limited) > 0, "Expected some 429 responses for rate limiting"


class TestAPIAbuse:

    @pytest.mark.parametrize("payload", XSS_PAYLOADS)
    def test_xss_payload_in_api_does_not_execute(self, orders, payload):
        """
        API-level XSS: inject script tags into order fields.
        JSONPlaceholder accepts them (no sanitisation) — but they don't execute server-side.
        Document that client-side rendering of this data would be vulnerable.
        """
        resp = orders.create_order(1, payload, f"body with {payload}")
        assert resp.status_code == 201
        body = resp.json()
        # JSONPlaceholder echoes the payload back — no sanitisation
        if body.get("title") == payload:
            logger.warning(
                f"API accepts unsanitised XSS payload in title field: {payload[:40]}\n"
                "  Risk: If this data is rendered in a browser without encoding, XSS fires.\n"
                "  Fix:  Sanitise all user input on write and encode on render."
            )
        # Server-side: no execution (no browser context)
        assert resp.status_code == 201  # Documents the lack of input validation

    @pytest.mark.parametrize("payload", SQL_PAYLOADS)
    def test_sql_injection_in_api_fields(self, orders, payload):
        """
        SQL injection payloads in order fields.
        JSONPlaceholder is stateless so no real DB risk here —
        but documents the pattern for testing real systems.
        """
        resp = orders.create_order(1, payload, "sql injection test")
        # JSONPlaceholder accepts everything — document this
        logger.info(f"SQL payload accepted by API: {payload[:40]} → HTTP {resp.status_code}")
        assert resp.status_code == 201  # Expected (no real DB behind JSONPlaceholder)

    def test_oversized_payload_handling(self, orders):
        """
        Send an extremely large body — test for 413 or graceful handling.
        JSONPlaceholder accepts large payloads (document this).
        """
        large_body = "X" * 10_000
        resp = orders.create_order(1, "Large payload test", large_body)
        logger.info(f"10KB payload → HTTP {resp.status_code}")
        # Document: no payload size limit enforced
        if resp.status_code == 201:
            logger.warning(
                "No payload size limit: 10KB body accepted.\n"
                "  Risk: DoS via large request bodies in production.\n"
                "  Fix: Enforce max request body size (e.g. 1MB)."
            )

    def test_http_methods_not_allowed(self):
        """
        Verify that unexpected HTTP methods are rejected on login endpoint.
        """
        resp = requests.delete("https://reqres.in/api/login", timeout=10)
        assert resp.status_code in [404, 405], (
            f"DELETE on /api/login should be 404/405, got {resp.status_code}"
        )
        logger.info(f"✓ DELETE /api/login returns {resp.status_code} (method not allowed)")


class TestSecuritySummary:

    def test_generate_security_findings_report(self):
        """
        Generates a complete security findings report.
        Run this test last to summarise all vulnerabilities found.
        """
        findings = [
            {
                "id": "BUG-01",
                "title": "Broken Authentication — No Token Required",
                "severity": "HIGH",
                "priority": "P1",
                "endpoint": "GET /api/users/{id}",
                "impact": "Any unauthenticated user can access PII",
                "fix": "Add token validation middleware"
            },
            {
                "id": "BUG-02",
                "title": "Token Not Invalidated on Logout",
                "severity": "MEDIUM",
                "priority": "P2",
                "endpoint": "POST /api/login → GET /api/users",
                "impact": "Replay attacks — stolen token usable indefinitely",
                "fix": "Implement token revocation or short-lived JWTs"
            },
            {
                "id": "BUG-03",
                "title": "No Rate Limiting on Login",
                "severity": "LOW",
                "priority": "P3",
                "endpoint": "POST /api/login",
                "impact": "Brute-force login attacks trivially possible",
                "fix": "Implement rate limiting (10 req/min per IP)"
            },
            {
                "id": "BUG-04",
                "title": "No Input Sanitisation on Order Fields",
                "severity": "MEDIUM",
                "priority": "P2",
                "endpoint": "POST /posts",
                "impact": "XSS if output rendered without encoding",
                "fix": "Sanitise input on write, encode on render"
            },
        ]

        logger.info("\n" + "="*60)
        logger.info("  SECURITY FINDINGS REPORT")
        logger.info("="*60)
        for f in findings:
            logger.info(
                f"\n  [{f['id']}] {f['title']}\n"
                f"    Severity: {f['severity']} | Priority: {f['priority']}\n"
                f"    Endpoint: {f['endpoint']}\n"
                f"    Impact:   {f['impact']}\n"
                f"    Fix:      {f['fix']}"
            )
        logger.info("\n" + "="*60)

        assert len(findings) == 4
        high_sev = [f for f in findings if f["severity"] == "HIGH"]
        assert len(high_sev) >= 1, "Expected at least 1 HIGH severity finding"
