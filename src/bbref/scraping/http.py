"""Polite HTTP helper for plain-HTML pages (requests + BeautifulSoup)."""

from __future__ import annotations

import logging
import time

import requests
from bs4 import BeautifulSoup

from bbref.config import BASE_URL

log = logging.getLogger(__name__)

_FALLBACK_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def _random_user_agent() -> str:
    """Pick a random desktop Chrome user agent (falls back to a fixed one)."""
    try:
        from random_user_agent.params import OperatingSystem, SoftwareName
        from random_user_agent.user_agent import UserAgent

        rotator = UserAgent(
            software_names=[SoftwareName.CHROME.value],
            operating_systems=[OperatingSystem.WINDOWS.value, OperatingSystem.LINUX.value],
            limit=100,
        )
        return rotator.get_random_user_agent()
    except Exception:  # package missing or its list could not be built
        return _FALLBACK_UA


class Fetcher:
    """``requests`` session that sleeps between calls and retries failures.

    Basketball-Reference rate-limits aggressively (roughly 20 requests/minute),
    so keep ``delay`` at 3 seconds or more.
    """

    def __init__(self, delay: float = 3.0, retries: int = 3) -> None:
        self.delay = delay
        self.retries = retries
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": _random_user_agent(), "Accept-Language": "en-US"})

    def soup(self, path: str) -> BeautifulSoup:
        """Download ``path`` (relative to the site root) and return parsed HTML."""
        url = path if path.startswith("http") else BASE_URL + path
        for attempt in range(1, self.retries + 1):
            time.sleep(self.delay)
            response = self.session.get(url, timeout=30)
            if response.status_code == 200:
                response.encoding = "utf-8"
                return BeautifulSoup(response.text, "html.parser")
            wait = self.delay * attempt * 4
            log.warning("GET %s -> %s (attempt %d/%d), waiting %.0fs",
                        url, response.status_code, attempt, self.retries, wait)
            time.sleep(wait)
        raise RuntimeError(f"Could not fetch {url}")


def slug_from_href(href: str) -> str:
    """``/players/j/jamesle01.html`` -> ``jamesle01``."""
    return href.rsplit("/", 1)[-1].removesuffix(".html")
