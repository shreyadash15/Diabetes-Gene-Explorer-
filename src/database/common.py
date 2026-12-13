"""Shared HTTP behavior and provenance types for database clients."""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

LOGGER = logging.getLogger("diabetes_gene_explorer.database")
DEFAULT_TIMEOUT = (5.0, 30.0)
load_dotenv()


class DatabaseError(RuntimeError):
    """Raised when a remote source cannot provide a valid record."""


@dataclass(frozen=True, slots=True)
class RetrievedRecord:
    """A normalized result with its source and UTC retrieval timestamp."""

    source: str
    source_url: str
    retrieved_at: str
    data: dict[str, Any]


def retrieved_record(source: str, url: str, data: dict[str, Any]) -> RetrievedRecord:
    return RetrievedRecord(
        source=source,
        source_url=url,
        retrieved_at=datetime.now(timezone.utc).isoformat(),
        data=data,
    )


class RateLimitedClient:
    """Requests session with transient retries, timeout, and per-client pacing."""

    _host_lock = threading.Lock()
    _host_last_request: dict[str, float] = {}
    _host_min_interval: dict[str, float] = {}

    def __init__(
        self,
        *,
        user_agent: str = "DiabetesGeneExplorer/0.1 (educational bioinformatics project)",
        timeout: tuple[float, float] = DEFAULT_TIMEOUT,
        min_interval: float = 0.0,
        session: requests.Session | None = None,
    ) -> None:
        self.timeout = timeout
        self.min_interval = min_interval
        self._last_request = 0.0
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept": "application/json"})
        retry = Retry(
            total=3,
            connect=3,
            read=2,
            status=3,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET", "POST"}),
            respect_retry_after_header=True,
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    def request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        host = urlparse(url).netloc
        with self._host_lock:
            interval = max(self.min_interval, self._host_min_interval.get(host, 0.0))
            self._host_min_interval[host] = interval
            now = time.monotonic()
            elapsed = now - self._host_last_request.get(host, 0.0)
            wait_for = max(0.0, interval - elapsed)
            if wait_for:
                time.sleep(wait_for)
            now = time.monotonic()
            self._last_request = now
            self._host_last_request[host] = now
        kwargs.setdefault("timeout", self.timeout)
        try:
            response = self.session.request(method, url, **kwargs)
            response.raise_for_status()
            return response
        except requests.Timeout as exc:
            LOGGER.warning("Timeout querying %s", url)
            raise DatabaseError(f"The database request timed out: {url}") from exc
        except requests.RequestException as exc:
            LOGGER.warning("Request failed for %s: %s", url, exc)
            raise DatabaseError(f"The database request failed: {exc}") from exc

    def get_json(self, url: str, **kwargs: Any) -> Any:
        response = self.request("GET", url, **kwargs)
        try:
            return response.json()
        except requests.JSONDecodeError as exc:
            raise DatabaseError(f"The database returned invalid JSON: {url}") from exc


def ncbi_params() -> dict[str, str]:
    """Return optional NCBI credentials without exposing them in source."""

    params: dict[str, str] = {}
    email = os.getenv("NCBI_EMAIL", "").strip()
    api_key = os.getenv("NCBI_API_KEY", "").strip()
    if email:
        params["email"] = email
    if api_key:
        params["api_key"] = api_key
    return params
