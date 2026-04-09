"""
Centralised logger — captures request/response details for observability.
Every API call logs: timestamp, method, URL, status, response time, body snippet.
"""
import logging
import time
import json
from datetime import datetime

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s"
logging.basicConfig(format=LOG_FORMAT, level=logging.DEBUG)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def log_request(logger, method: str, url: str, payload=None):
    body = json.dumps(payload)[:200] if payload else "—"
    logger.info(f"REQUEST  {method} {url}  body={body}")


def log_response(logger, response, start_time: float):
    elapsed_ms = int((time.time() - start_time) * 1000)
    body_snippet = response.text[:300] if response.text else "—"
    logger.info(
        f"RESPONSE {response.status_code} ({elapsed_ms}ms)  body={body_snippet}"
    )
    return elapsed_ms
