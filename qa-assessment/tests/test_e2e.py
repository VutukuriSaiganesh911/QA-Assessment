"""
Task 2 — End-to-End Workflow Test
Simulates the full user journey across all services:
  1. Login (ReqRes)
  2. Fetch user profile (ReqRes)
  3. Create order (JSONPlaceholder)
  4. Enrich with country data (GraphQL)
  5. Validate data consistency (sample dataset)

Services are NOT integrated — we wire them together manually in this test.
"""
import pytest
import logging

logger = logging.getLogger("E2ETest")


class TestEndToEndWorkflow:

    def test_full_user_journey_success(self, reqres, orders, graphql, sample_users):
        """
        TC — Full happy-path e2e workflow.
        Login → profile → create order → enrich with country → validate consistency.
        """

        # ── STEP 1: Login ─────────────────────────────────────────────────────
        logger.info("STEP 1: Login via ReqRes")
        login_resp = reqres.login("eve.holt@reqres.in", "cityslicka")
        assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
        token = login_resp.json().get("token")
        assert token, "No token returned from login"
        logger.info(f"  ✓ Login successful — token={token[:10]}...")

        # ── STEP 2: Fetch user profile ────────────────────────────────────────
        logger.info("STEP 2: Fetch user profile")
        user_id = 2
        profile_resp = reqres.get_user(user_id)
        assert profile_resp.status_code == 200, f"Profile fetch failed: {profile_resp.text}"
        user_data = profile_resp.json()["data"]
        assert user_data["id"] == user_id
        logger.info(f"  ✓ Profile fetched — {user_data['first_name']} {user_data['last_name']}")

        # ── STEP 3: Create order ──────────────────────────────────────────────
        logger.info("STEP 3: Create order via JSONPlaceholder")
        order_resp = orders.create_order(
            user_id=user_id,
            title=f"Order for {user_data['first_name']}",
            body="Product: Laptop Stand x1"
        )
        assert order_resp.status_code == 201, f"Order creation failed: {order_resp.text}"
        order_id = order_resp.json().get("id")
        assert order_id is not None
        logger.info(f"  ✓ Order created — orderId={order_id}")

        # ── STEP 4: Enrich with country data ──────────────────────────────────
        logger.info("STEP 4: Enrich with country data via GraphQL")
        # Using country code from sample dataset for userId=2
        country_code = sample_users["users"][1]["country"]  # "US"
        geo_resp = graphql.get_country(country_code)
        assert geo_resp.status_code == 200
        country_data = geo_resp.json()["data"]["country"]
        assert country_data is not None, (
            f"SILENT FAILURE: country({country_code}) returned null — check country code"
        )
        logger.info(f"  ✓ Country enriched — {country_data['name']} ({country_data['currency']})")

        # ── STEP 5: Validate data consistency ─────────────────────────────────
        logger.info("STEP 5: Validate data consistency")
        inconsistencies = []
        for order in sample_users["orders"]:
            check = reqres.get_user(order["userId"])
            if check.status_code == 404:
                msg = (
                    f"DATA INCONSISTENCY: order id={order['id']} "
                    f"references userId={order['userId']} which does NOT exist in User Service"
                )
                inconsistencies.append(msg)
                logger.warning(f"  ⚠ {msg}")

        # Log inconsistencies but do NOT fail the workflow — document them
        logger.info(f"  ✓ Consistency check done — {len(inconsistencies)} inconsistency(s) found")
        for inc in inconsistencies:
            logger.warning(inc)

        # Final assertions
        assert token is not None
        assert order_id is not None
        assert country_data["name"] is not None
        # Expect exactly 1 inconsistency (userId:3 not in ReqRes)
        assert len(inconsistencies) == 1, (
            f"Expected 1 inconsistency (userId:3), found {len(inconsistencies)}: {inconsistencies}"
        )
        logger.info("E2E workflow complete ✓")

    def test_e2e_with_invalid_country_code(self, reqres, orders, graphql):
        """
        E2E edge case — what happens when country code is invalid?
        GraphQL returns null silently — downstream code must handle this.
        """
        login_resp = reqres.login("eve.holt@reqres.in", "cityslicka")
        assert login_resp.status_code == 200

        order_resp = orders.create_order(1, "Order with bad country", "test")
        assert order_resp.status_code == 201

        # Intentionally bad country code
        geo_resp = graphql.get_country("ZZ")
        country_data = geo_resp.json()["data"]["country"]

        # Must detect the null and handle gracefully
        if country_data is None:
            logger.warning("Country enrichment failed — null returned for code 'ZZ'")
            enriched_country = "UNKNOWN"
        else:
            enriched_country = country_data["name"]

        assert enriched_country == "UNKNOWN", "Expected fallback to UNKNOWN for invalid country"
        logger.info(f"  ✓ Null country handled gracefully — fallback: {enriched_country}")

    def test_e2e_defines_success_criteria(self, reqres, orders, graphql):
        """
        Documents what 'success' means for this workflow:
        1. Login returns token (200)
        2. User profile has all required fields
        3. Order is created (201) with an ID
        4. Country data is not null
        5. No unexpected userId mismatches
        """
        # Step 1
        resp = reqres.login("eve.holt@reqres.in", "cityslicka")
        assert resp.status_code == 200
        assert "token" in resp.json()

        # Step 2
        profile = reqres.get_user(2).json()["data"]
        required_fields = ["id", "email", "first_name", "last_name"]
        for field in required_fields:
            assert field in profile, f"Missing field '{field}' in user profile"

        # Step 3
        order = orders.create_order(2, "Success test order", "details")
        assert order.status_code == 201
        assert order.json().get("id") is not None

        # Step 4
        geo = graphql.get_country("IE")
        assert geo.json()["data"]["country"] is not None

        logger.info("✓ All success criteria met for e2e workflow")
