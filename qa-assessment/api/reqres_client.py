"""
ReqRes API Client — User Service
Handles: login, register, fetch user, list users.
Wraps every call with retry logic and full request/response logging.
"""
import time
import requests
from utils.retry import retry
from utils.logger import get_logger, log_request, log_response

BASE_URL = "https://reqres.in/api"
API_KEY = "pro_3a11b9a4b242e8673681550ee29164a0eda2717c7ece6dc5ded7088432a9322d"
logger = get_logger("ReqResClient")


class ReqResClient:
    def __init__(self, timeout=10):
        self.timeout = timeout
        self.session = requests.Session()
        self.token = None

    def _headers(self):
        h = {
            "Content-Type": "application/json",
            "x-api-key": API_KEY,
        }
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    @retry(max_attempts=3, delay=1.0)
    def login(self, email: str, password: str) -> requests.Response:
        url = f"{BASE_URL}/login"
        payload = {"email": email, "password": password}
        log_request(logger, "POST", url, payload)
        start = time.time()
        resp = self.session.post(url, json=payload, headers=self._headers(), timeout=self.timeout)
        log_response(logger, resp, start)
        if resp.status_code == 200:
            self.token = resp.json().get("token")
            logger.info(f"Login successful — token={self.token}")
        return resp

    @retry(max_attempts=3, delay=1.0)
    def register(self, email: str, password: str) -> requests.Response:
        url = f"{BASE_URL}/register"
        payload = {"email": email, "password": password}
        log_request(logger, "POST", url, payload)
        start = time.time()
        resp = self.session.post(url, json=payload, headers=self._headers(), timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=3, delay=1.0)
    def get_user(self, user_id: int) -> requests.Response:
        url = f"{BASE_URL}/users/{user_id}"
        log_request(logger, "GET", url)
        start = time.time()
        resp = self.session.get(url, headers=self._headers(), timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=3, delay=1.0)
    def get_user_no_auth(self, user_id: int) -> requests.Response:
        """Intentionally called without auth token — used for security testing."""
        url = f"{BASE_URL}/users/{user_id}"
        log_request(logger, "GET (no auth)", url)
        start = time.time()
        resp = self.session.get(url, headers={"Content-Type": "application/json", "x-api-key": API_KEY}, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=3, delay=1.0)
    def get_user_fake_token(self, user_id: int) -> requests.Response:
        """Called with a fake token — used for security testing."""
        url = f"{BASE_URL}/users/{user_id}"
        headers = {"Content-Type": "application/json", "x-api-key": API_KEY, "Authorization": "Bearer faketoken_xyz_123"}
        log_request(logger, "GET (fake token)", url)
        start = time.time()
        resp = self.session.get(url, headers=headers, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=3, delay=1.0)
    def list_users(self, page: int = 1) -> requests.Response:
        url = f"{BASE_URL}/users"
        log_request(logger, "GET", f"{url}?page={page}")
        start = time.time()
        resp = self.session.get(url, params={"page": page}, headers=self._headers(), timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    def logout(self):
        self.token = None
        logger.info("Logged out — token cleared")
