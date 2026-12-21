"""Small HTTP helpers shared by the collectors."""

from __future__ import annotations

import time
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def make_session() -> requests.Session:
    """Return a session with retries and a descriptive User-Agent."""
    session = requests.Session()
    retry = Retry(
        total=5,
        backoff_factor=0.6,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update(
        {
            "User-Agent": "nanning-bird-map/0.1 (course project; contact: student@example.com)",
            "Accept": "application/json",
        }
    )
    return session


def get_json(session: requests.Session, url: str, params: dict[str, Any], timeout: int = 60) -> dict:
    """GET JSON with a short pause to be polite to public APIs."""
    response = session.get(url, params=params, timeout=timeout)
    response.raise_for_status()
    time.sleep(0.15)
    return response.json()
