"""
httpbin Client — Reliability & Chaos Layer
Used for: delay simulation, status code testing, auth header testing,
request reflection, and chaos/failure scenarios.
"""
import time
import requests
from utils.retry import retry
from utils.logger import get_logger, log_request, log_response

BASE_URL = "https://httpbin.org"
logger = get_logger("HttpbinClient")


class HttpbinClient:
    def __init__(self, timeout=15):
        self.timeout = timeout
        self.session = requests.Session()

    @retry(max_attempts=2, delay=0.5)
    def get_delay(self, seconds: int) -> requests.Response:
        """Simulates a slow API response — core tool for timeout/chaos testing."""
        url = f"{BASE_URL}/delay/{seconds}"
        log_request(logger, "GET", url)
        start = time.time()
        resp = self.session.get(url, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    def get_delay_with_short_timeout(self, delay_seconds: int, timeout: float) -> requests.Response:
        """
        Intentionally uses a shorter timeout than the delay.
        Expects requests.exceptions.Timeout — used in chaos testing.
        """
        url = f"{BASE_URL}/delay/{delay_seconds}"
        log_request(logger, "GET (short timeout)", url)
        return self.session.get(url, timeout=timeout)

    @retry(max_attempts=2, delay=0.5)
    def get_status(self, code: int) -> requests.Response:
        url = f"{BASE_URL}/status/{code}"
        log_request(logger, "GET", url)
        start = time.time()
        resp = self.session.get(url, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=2, delay=0.5)
    def get_bearer_auth(self, token: str) -> requests.Response:
        """Tests bearer token auth header handling."""
        url = f"{BASE_URL}/bearer"
        headers = {"Authorization": f"Bearer {token}"}
        log_request(logger, "GET", url)
        start = time.time()
        resp = self.session.get(url, headers=headers, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=2, delay=0.5)
    def post_anything(self, payload: dict) -> requests.Response:
        """Reflects back exactly what was sent — useful for request verification."""
        url = f"{BASE_URL}/anything"
        log_request(logger, "POST", url, payload)
        start = time.time()
        resp = self.session.post(url, json=payload, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp
