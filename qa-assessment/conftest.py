"""
conftest.py — Shared pytest fixtures.
All API clients and browser drivers are created once per session/module
and shared across tests to avoid redundant logins and setup overhead.
"""
import pytest
import os
from api.reqres_client import ReqResClient
from api.jsonplaceholder_client import OrdersClient
from api.graphql_client import GraphQLClient
from api.httpbin_client import HttpbinClient

# ─── Credentials (public test accounts from ReqRes docs) ──────────────────────
VALID_EMAIL    = "eve.holt@reqres.in"
VALID_PASSWORD = "cityslicka"
REG_EMAIL      = "sydney@fife"
REG_PASSWORD   = "pistol"


# ─── API Client Fixtures ──────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def reqres():
    """Authenticated ReqRes client — login once for the whole test session."""
    client = ReqResClient()
    resp = client.login(VALID_EMAIL, VALID_PASSWORD)
    assert resp.status_code == 200, f"Session login failed: {resp.text}"
    return client


@pytest.fixture(scope="session")
def reqres_no_auth():
    """Unauthenticated ReqRes client — used for security tests."""
    return ReqResClient()


@pytest.fixture(scope="session")
def orders():
    return OrdersClient()


@pytest.fixture(scope="session")
def graphql():
    return GraphQLClient()


@pytest.fixture(scope="session")
def httpbin():
    return HttpbinClient()


# ─── Data Fixtures ────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def valid_credentials():
    return {"email": VALID_EMAIL, "password": VALID_PASSWORD}


@pytest.fixture(scope="session")
def sample_users():
    """
    Sample user/order dataset from the assessment brief.
    userId: 3 intentionally does NOT exist in ReqRes — used to test inconsistency detection.
    """
    return {
        "users": [
            {"id": 1, "email": "test1@test.com", "country": "IE"},
            {"id": 2, "email": "test2@test.com", "country": "US"},
        ],
        "orders": [
            {"id": 101, "userId": 1, "amount": 100},
            {"id": 102, "userId": 3, "amount": 200},  # userId 3 does NOT exist
        ]
    }


# ─── Browser Fixture (optional — only used if Selenium tests run) ─────────────

@pytest.fixture(scope="module")
def browser():
    """
    Headless Chrome driver via webdriver-manager.
    Scope is module — one browser per test file.
    Falls back gracefully if Chrome is not installed.
    """
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager

        options = Options()
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1280,800")

        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options
        )
        driver.implicitly_wait(5)
        yield driver
        driver.quit()

    except Exception as e:
        pytest.skip(f"Chrome not available — skipping UI tests: {e}")
