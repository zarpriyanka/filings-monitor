import pytest
from pydantic import ValidationError
from sqlalchemy import select

from processor.handler import lambda_handler, local_event
from processor.parser import ParseError, parse_release
from shared.db import Release, new_session
from shared.storage import raw_key

KEY = raw_key("2026-903")


def test_parser_keeps_only_the_release(release_html, metadata):
    release = parse_release(release_html, metadata, KEY)
    assert release.title == "Sample Adviser Charged Over Reporting"
    assert release.body.split("\n\n") == [
        "Washington D.C., Dec. 3, 2026 —",
        "Example Advisers LLC agreed to pay a 5% penalty.",
        "First finding",
        "Second finding",
    ]


def test_parser_rejects_page_without_headline(metadata):
    with pytest.raises(ParseError):
        parse_release("<main><p>Maintenance</p></main>", metadata, KEY)


def test_parser_rejects_missing_metadata(release_html):
    with pytest.raises(ValidationError):
        parse_release(release_html, {}, KEY)


def test_same_event_twice_gives_one_row(db, store, release_html, metadata):
    store.save(KEY, release_html, metadata)
    event = local_event("test-bucket")
    assert lambda_handler(event, None) == {"processed": 1}
    lambda_handler(event, None)
    with new_session() as session:
        rows = session.scalars(select(Release)).all()
    assert [r.release_number for r in rows] == ["2026-903"]


def test_bad_page_is_reported_but_good_page_is_saved(db, store, release_html, metadata):
    store.save(raw_key("2026-900"), "<main></main>", metadata)
    store.save(KEY, release_html, metadata)
    with pytest.raises(RuntimeError, match="2026-900"):
        lambda_handler(local_event("test-bucket"), None)
    with new_session() as session:
        assert session.scalar(select(Release.release_number)) == "2026-903"
