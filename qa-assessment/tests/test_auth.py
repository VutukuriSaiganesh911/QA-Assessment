"""
Task 2 & 3 — Authentication & User Service Tests
Tests: login, register, get user, pagination, schema validation, security
Covers: TC01 → TC10
"""
import pytest
import jsonschema
from api.reqres_client import ReqResClient

# ─── JSON Schemas ──────────────────────────────────────────────────────────────

LOGIN_SCHEMA = {
    "type": "object",
    "required": ["token"],
    "properties": {
        "token": {"type": "string", "minLength": 1}
    }
}

USER_SCHEMA = {
    "type": "object",
    "required": ["data"],
    "properties": {
        "data": {
            "type": "object",
            "required": ["id", "email", "first_name", "last_name", "avatar"],
            "properties": {
                "id":         {"type": "integer"},
                "email":      {"type": "string"},
                "first_name": {"type": "string"},
                "last_name":  {"type": "string"},
                "avatar":     {"type": "string"},
            }
        }
    }
}

LIST_SCHEMA = {
    "type": "object",
    "required": ["page", "per_page", "total", "total_pages", "data"],
    "properties": {
        "page":        {"type": "integer"},
        "per_page":    {"type": "integer"},
        "total":       {"type": "integer"},
        "total_pages": {"type": "integer"},
        "data":        {"type": "array", "minItems": 1}
    }
}


# ─── Parametrized test data ────────────────────────────────────────────────────

VALID_LOGIN_DATA = [
    ("eve.holt@reqres.in",   "cityslicka"),
    ("michael.lawson@reqres.in", "password123"),  # ReqRes accepts any password for known users
]

INVALID_LOGIN_DATA = [
    ("invalid@email.com",  "wrongpass",  400),
    ("eve.holt@reqres.in", "",           400),   # missing password
    ("",                   "cityslicka", 400),   # missing email
]


# ─── TC01, TC02, TC03 — Login tests ──────────────────────────────────────────

class TestLogin:

    def test_TC01_valid_login_returns_200_and_token(self, valid_credentials):
        """TC01 — Valid login returns HTTP 200 and a token."""
        client = ReqResClient()
        resp = client.login(valid_credentials["email"], valid_credentials["password"])
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
        body = resp.json()
        assert "token" in body, f"No token in response: {body}"
        assert len(body["token"]) > 0, "Token is empty"

    @pytest.mark.parametrize("email,password,expected_status", INVALID_LOGIN_DATA)
    def test_TC02_TC03_invalid_login(self, email, password, expected_status):
        """TC02/TC03 — Invalid credentials and missing fields return 400."""
        client = ReqResClient()
        resp = client.login(email, password)
        assert resp.status_code == expected_status, (
            f"Email='{email}' | Password='{password}' — Expected {expected_status}, got {resp.status_code} | {resp.text}"
        )
        body = resp.json()
        assert "error" in body, f"Expected 'error' key in body: {body}"

    def test_TC10_login_response_schema(self, valid_credentials):
        """TC10 — Login response body matches expected JSON schema."""
        client = ReqResClient()
        resp = client.login(valid_credentials["email"], valid_credentials["password"])
        assert resp.status_code == 200
        jsonschema.validate(instance=resp.json(), schema=LOGIN_SCHEMA)


# ─── TC04, TC05 — Get User ────────────────────────────────────────────────────

class TestGetUser:

    def test_TC04_get_existing_user_returns_200(self, reqres):
        """TC04 — Fetching an existing user returns 200 and correct schema."""
        resp = reqres.get_user(2)
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
        jsonschema.validate(instance=resp.json(), schema=USER_SCHEMA)
        data = resp.json()["data"]
        assert data["id"] == 2
        assert "@" in data["email"]

    def test_TC05_get_nonexistent_user_returns_404(self, reqres):
        """TC05 — Fetching user 999 returns 404."""
        resp = reqres.get_user(999)
        assert resp.status_code == 404, f"Expected 404, got {resp.status_code} | {resp.text}"

    @pytest.mark.parametrize("user_id", [1, 2, 3, 4, 5, 6])
    def test_data_driven_user_fetch(self, reqres, user_id):
        """Data-driven — all known ReqRes user IDs return 200."""
        resp = reqres.get_user(user_id)
        assert resp.status_code == 200, f"User {user_id} — Expected 200, got {resp.status_code}"
        assert resp.json()["data"]["id"] == user_id


# ─── TC06, TC07 — Security: Auth bypass ──────────────────────────────────────

class TestAuthSecurity:

    def test_TC06_get_user_without_token(self, reqres_no_auth):
        """
        TC06 — SECURITY BUG: GET /api/users/2 without token.
        ReqRes returns 200 (BUG — should be 401).
        This test DOCUMENTS the bug rather than asserting it is fixed.
        """
        resp = reqres_no_auth.get_user_no_auth(2)
        # Document the actual behavior
        if resp.status_code == 200:
            pytest.xfail(
                "SECURITY BUG CONFIRMED: GET /api/users/2 returns 200 without auth token. "
                "Expected 401. This is a broken authentication vulnerability."
            )
        else:
            assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"

    def test_TC07_get_user_with_fake_token(self, reqres_no_auth):
        """
        TC07 — Fake token should be rejected with 401.
        ReqRes also returns 200 here — documents second auth bypass.
        """
        resp = reqres_no_auth.get_user_fake_token(2)
        if resp.status_code == 200:
            pytest.xfail(
                "SECURITY BUG: Fake token accepted. GET /api/users/2 with "
                "Authorization: Bearer faketoken_xyz returned 200. Expected 401."
            )
        else:
            assert resp.status_code == 401

    def test_replay_attack_token_reuse(self, valid_credentials):
        """
        TC — Replay attack: logout then reuse old token.
        ReqRes has no session invalidation — token still works after logout (BUG).
        """
        client = ReqResClient()
        resp = client.login(valid_credentials["email"], valid_credentials["password"])
        old_token = resp.json().get("token")
        client.logout()

        # Now try using old token
        client.token = old_token
        resp2 = client.get_user(2)
        if resp2.status_code == 200:
            pytest.xfail(
                "SECURITY BUG: Token remains valid after logout (replay attack possible). "
                "Expected 401 after session end."
            )


# ─── TC08 — Pagination ────────────────────────────────────────────────────────

class TestPagination:

    def test_TC08_paginated_users_list(self, reqres):
        """TC08 — Paginated user list returns correct structure."""
        resp = reqres.list_users(page=2)
        assert resp.status_code == 200
        body = resp.json()
        jsonschema.validate(instance=body, schema=LIST_SCHEMA)
        assert body["page"] == 2
        assert len(body["data"]) > 0

    def test_first_page_different_from_second_page(self, reqres):
        """Edge case — page 1 and page 2 must return different user sets."""
        page1 = reqres.list_users(page=1).json()["data"]
        page2 = reqres.list_users(page=2).json()["data"]
        ids_page1 = {u["id"] for u in page1}
        ids_page2 = {u["id"] for u in page2}
        assert ids_page1.isdisjoint(ids_page2), "Same users returned on different pages — pagination broken"


# ─── TC09 — Register ─────────────────────────────────────────────────────────

class TestRegister:

    def test_TC09_register_new_user(self):
        """TC09 — Register returns 200 with id and token."""
        client = ReqResClient()
        resp = client.register("sydney@fife", "pistol")
        assert resp.status_code == 200
        body = resp.json()
        assert "id" in body or "token" in body, f"Expected id/token in response: {body}"

    def test_register_without_password_returns_400(self):
        """Negative — register without password returns 400."""
        client = ReqResClient()
        resp = client.register("nopassword@test.com", "")
        assert resp.status_code == 400
        assert "error" in resp.json()
