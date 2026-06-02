import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
from src.utils.logger import logger

# Default timeout settings
DEFAULT_TIMEOUT = 10.0

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10))
def get_with_retry(url: str, timeout: float = DEFAULT_TIMEOUT) -> httpx.Response:
    """Perform a GET request with retry logic.
    Retries up to 3 times with exponential back‑off.
    Logs each attempt.
    """
    logger.info("http_get_retry", url=url, timeout=timeout)
    response = httpx.get(url, timeout=timeout)
    response.raise_for_status()
    return response
