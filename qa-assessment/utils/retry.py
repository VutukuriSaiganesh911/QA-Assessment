"""
Retry utility — wraps API calls with configurable retry logic.
Used across all API clients to handle transient failures gracefully.
"""
import time
import logging
import functools

logger = logging.getLogger(__name__)


def retry(max_attempts=3, delay=1.0, exceptions=(Exception,), backoff=2.0):
    """
    Decorator that retries a function on failure.

    Args:
        max_attempts: Maximum number of attempts before giving up.
        delay:        Initial delay in seconds between retries.
        exceptions:   Tuple of exception types to catch and retry on.
        backoff:      Multiplier applied to delay after each retry.

    Usage:
        @retry(max_attempts=3, delay=0.5)
        def call_api():
            ...
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            attempt = 1
            current_delay = delay
            last_exception = None

            while attempt <= max_attempts:
                try:
                    result = func(*args, **kwargs)
                    if attempt > 1:
                        logger.info(f"[retry] {func.__name__} succeeded on attempt {attempt}")
                    return result
                except exceptions as e:
                    last_exception = e
                    logger.warning(
                        f"[retry] {func.__name__} failed on attempt {attempt}/{max_attempts}: {e}"
                    )
                    if attempt < max_attempts:
                        logger.debug(f"[retry] Waiting {current_delay:.1f}s before retry...")
                        time.sleep(current_delay)
                        current_delay *= backoff
                    attempt += 1

            logger.error(f"[retry] {func.__name__} failed after {max_attempts} attempts")
            raise last_exception

        return wrapper
    return decorator
