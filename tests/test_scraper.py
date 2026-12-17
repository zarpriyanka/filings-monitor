"""Runs the scraper against a fake sec.gov. Nothing here touches the internet."""

from datetime import date

import httpx
import pytest

from scraper.handler import scrape
from scraper.sec import FEED_URL, ScrapeError, SecScraper, parse_feed
from tests.conftest import FIXTURES


class FakeSite:
    def __init__(self):
        self.broken = set()  # URLs containing any of these return 500
        self.visits = []
        client = httpx.Client(transport=httpx.MockTransport(self.respond))
        self.scraper = SecScraper(client, delay_seconds=0)

    def respond(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.visits.append(url)
        if any(part in url for part in self.broken):
            return httpx.Response(500)
        name = "feed.xml" if url == FEED_URL else "release.html"
        return httpx.Response(200, content=(FIXTURES / name).read_bytes())


@pytest.fixture
def site():
    return FakeSite()


def test_lists_newest_releases_up_to_limit(site):
    releases = site.scraper.list_releases(limit=2)
    assert [r.release_number for r in releases] == ["2026-903", "2026-902"]
    assert releases[0].url == "https://www.sec.gov/newsroom/press-releases/2026-903-sample-c"


def test_date_stays_in_the_sec_time_zone(site):
    # 9:30 pm in Washington is already the next day in UTC
    assert site.scraper.list_releases(limit=1)[0].published_on == date(2026, 12, 3)


@pytest.mark.parametrize("xml", [b"<html>Blocked", b"<rss><channel></channel></rss>"])
def test_unusable_feed_is_an_error(xml):
    with pytest.raises(ScrapeError):
        parse_feed(xml)


def test_refused_feed_is_an_error(site):
    site.broken.add("rss")
    with pytest.raises(ScrapeError, match="returned 500"):
        site.scraper.list_releases(limit=5)


def test_second_run_skips_saved_pages(site, store):
    assert scrape(site.scraper, store, 3) == {"saved": 3, "skipped": 0, "failed": 0}
    site.visits.clear()
    assert scrape(site.scraper, store, 3) == {"saved": 0, "skipped": 3, "failed": 0}
    assert site.visits == [FEED_URL]


def test_one_broken_page_does_not_stop_the_rest(site, store):
    site.broken.add("2026-902")
    assert scrape(site.scraper, store, 3) == {"saved": 2, "skipped": 0, "failed": 1}
    assert not store.exists("raw/sec/2026-902.html")
