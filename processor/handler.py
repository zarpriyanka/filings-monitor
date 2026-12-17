"""Lambda 2: runs when a raw page lands in S3, parses it and saves it to Postgres."""

import json
import logging
from urllib.parse import unquote_plus

from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from processor.parser import ParseError, parse_release
from shared.config import get_settings
from shared.db import Release, new_session
from shared.schemas import ParsedRelease
from shared.storage import RawPageStore

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logging.getLogger("botocore").setLevel(logging.WARNING)
log = logging.getLogger("processor")
log.setLevel(logging.INFO)  # Lambda sets up logging first and hides INFO by default


def save_release(session: Session, release: ParsedRelease) -> None:
    """Insert, or update if we already have it, so a repeated event is harmless."""
    values = release.model_dump()
    updates = {k: v for k, v in values.items() if k != "release_number"}
    session.execute(
        insert(Release)
        .values(**values)
        .on_conflict_do_update(
            index_elements=[Release.release_number],
            set_={**updates, "updated_at": func.now()},
        )
    )


def lambda_handler(event, context):
    failed = []
    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = unquote_plus(record["s3"]["object"]["key"])  # S3 URL-encodes keys in events
        try:
            html, metadata = RawPageStore(bucket).load(key)
            release = parse_release(html, metadata, key)
        except (ParseError, ValidationError) as err:
            log.error("Could not parse %s: %s", key, err)
            failed.append(key)
            continue
        with new_session() as session, session.begin():
            save_release(session, release)
        log.info("Processed %s", release.release_number)

    if failed:
        # Fail the run so AWS shows it as an error rather than a silent success.
        raise RuntimeError(f"{len(failed)} page(s) failed: {', '.join(failed)}")
    return {"processed": len(event["Records"])}


def local_event(bucket: str) -> dict:
    """The event S3 would send, built for every page in the local bucket."""
    return {
        "Records": [
            {"s3": {"bucket": {"name": bucket}, "object": {"key": key}}}
            for key in RawPageStore(bucket).list_keys()
        ]
    }


if __name__ == "__main__":
    print(json.dumps(lambda_handler(local_event(get_settings().s3_bucket), None)))
