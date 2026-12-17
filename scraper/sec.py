"""Finds SEC press releases in the official RSS feed and downloads their pages."""

import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date
from email.utils import parsedate_to_datetime

import httpx

FEED_URL = "https://www.sec.gov/news/pressreleases.rss"
# Example: https://www.sec.gov/newsroom/press-releases/2026-132-sec-approves-...
RELEASE_URL = re.compile(r"https://www\.sec\.gov/newsroom/press-releases/(\d{4}-\d+)(?:-.*)?")


class ScrapeError(Exception):
    pass


@dataclass(frozen=True)
class ListedRelease:
    release_number: str
    published_on: date
    url: str


def parse_feed(xml: bytes) -> list[ListedRelease]:
    """The feed lists the 25 newest releases, newest first."""
    try:
        items = ET.fromstring(xml).findall("./channel/item")
    except ET.ParseError as err:
        raise ScrapeError(f"The SEC feed is not valid XML: {err}") from err

    releases = []
    for item in items:
        url = (item.findtext("link") or "").strip()
        match = RELEASE_URL.fullmatch(url)
        if not match:
            continue
        try:
            published = parsedate_to_datetime((item.findtext("pubDate") or "").strip())
        except ValueError as err:
            raise ScrapeError(f"Unexpected date for {url}") from err
        releases.append(ListedRelease(match.group(1), published.date(), url))
    if not releases:
        raise ScrapeError("No releases found. The SEC feed format may have changed.")
    return releases


class SecScraper:
    def __init__(self, client: httpx.Client, delay_seconds: float):
        self.client = client
        self.delay_seconds = delay_seconds
        self._requested_before = False

    def _get(self, url: str) -> httpx.Response:
        if self._requested_before:
            time.sleep(self.delay_seconds)
        self._requested_before = True
        try:
            response = self.client.get(url)
        except httpx.HTTPError as err:
            raise ScrapeError(f"{url} failed: {err}") from err
        if response.status_code != 200:
            raise ScrapeError(f"{url} returned {response.status_code}")
        return response

    def list_releases(self, limit: int) -> list[ListedRelease]:
        return parse_feed(self._get(FEED_URL).content)[:limit]

    def fetch_html(self, url: str) -> str:
        return self._get(url).text
