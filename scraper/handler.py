"""Lambda 1: find new SEC press releases and save the raw pages to S3."""

import json
import logging

import httpx

from scraper.sec import ScrapeError, SecScraper
from shared.config import get_settings
from shared.storage import RawPageStore, raw_key

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logging.getLogger("botocore").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("scraper")
log.setLevel(logging.INFO)  # Lambda sets up logging first and hides INFO by default


def scrape(scraper: SecScraper, store: RawPageStore, limit: int) -> dict[str, int]:
    counts = {"saved": 0, "skipped": 0, "failed": 0}
    for release in scraper.list_releases(limit):
        key = raw_key(release.release_number)
        if store.exists(key):
            counts["skipped"] += 1
            continue
        try:
            html = scraper.fetch_html(release.url)
        except ScrapeError as err:
            # One bad page shouldn't stop the rest. It is retried next run,
            # because nothing was saved for it.
            log.error("Could not fetch %s: %s", release.release_number, err)
            counts["failed"] += 1
            continue
        store.save(
            key,
            html,
            {
                "release-number": release.release_number,
                "published-on": release.published_on.isoformat(),
                "source-url": release.url,
            },
        )
        log.info("Saved %s", key)
        counts["saved"] += 1
    return counts


def lambda_handler(event, context):
    settings = get_settings()
    if "@" not in settings.contact_email:
        raise ValueError("Set CONTACT_EMAIL. The SEC asks automated tools to identify themselves.")

    store = RawPageStore(settings.s3_bucket)
    store.ensure_local_bucket()
    with httpx.Client(
        headers={"User-Agent": f"Filings Monitor {settings.contact_email}"},
        timeout=30,
        follow_redirects=True,
    ) as client:
        scraper = SecScraper(client, settings.request_delay_seconds)
        return scrape(scraper, store, settings.max_releases)


if __name__ == "__main__":
    print(json.dumps(lambda_handler({}, None)))
