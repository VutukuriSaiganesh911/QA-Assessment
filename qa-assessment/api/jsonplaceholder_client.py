"""
JSONPlaceholder API Client — Orders Service
We treat /posts as orders:
  userId  → the user who placed the order
  title   → order name / reference
  body    → order details
"""
import time
import requests
from utils.retry import retry
from utils.logger import get_logger, log_request, log_response

BASE_URL = "https://jsonplaceholder.typicode.com"
logger = get_logger("OrdersClient")


class OrdersClient:
    def __init__(self, timeout=10):
        self.timeout = timeout
        self.session = requests.Session()

    @retry(max_attempts=3, delay=1.0)
    def create_order(self, user_id: int, title: str, body: str) -> requests.Response:
        url = f"{BASE_URL}/posts"
        payload = {"userId": user_id, "title": title, "body": body}
        log_request(logger, "POST", url, payload)
        start = time.time()
        resp = self.session.post(url, json=payload, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=3, delay=1.0)
    def create_empty_order(self) -> requests.Response:
        """Sends empty body — tests server-side validation (expects bug: 201 returned)."""
        url = f"{BASE_URL}/posts"
        log_request(logger, "POST (empty)", url, {})
        start = time.time()
        resp = self.session.post(url, json={}, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=3, delay=1.0)
    def get_order(self, order_id: int) -> requests.Response:
        url = f"{BASE_URL}/posts/{order_id}"
        log_request(logger, "GET", url)
        start = time.time()
        resp = self.session.get(url, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=3, delay=1.0)
    def list_orders(self) -> requests.Response:
        url = f"{BASE_URL}/posts"
        log_request(logger, "GET", url)
        start = time.time()
        resp = self.session.get(url, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=3, delay=1.0)
    def list_orders_by_user(self, user_id: int) -> requests.Response:
        url = f"{BASE_URL}/posts"
        log_request(logger, "GET", f"{url}?userId={user_id}")
        start = time.time()
        resp = self.session.get(url, params={"userId": user_id}, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=3, delay=1.0)
    def update_order(self, order_id: int, title: str, body: str, user_id: int) -> requests.Response:
        url = f"{BASE_URL}/posts/{order_id}"
        payload = {"id": order_id, "userId": user_id, "title": title, "body": body}
        log_request(logger, "PUT", url, payload)
        start = time.time()
        resp = self.session.put(url, json=payload, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    @retry(max_attempts=3, delay=1.0)
    def delete_order(self, order_id: int) -> requests.Response:
        url = f"{BASE_URL}/posts/{order_id}"
        log_request(logger, "DELETE", url)
        start = time.time()
        resp = self.session.delete(url, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp
