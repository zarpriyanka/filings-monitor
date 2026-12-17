from datetime import date

import pytest

from api.app import create_app
from shared.db import Release, ReleaseAnalysis, new_session


@pytest.fixture
def client(db):
    with new_session() as session, session.begin():
        for number, title, day, body in [
            ("2026-1", "Adviser charged", date(2026, 1, 5), "A 5% penalty"),
            ("2026-2", "Budget approved", date(2026, 2, 5), "Annual budget"),
            ("2026-3", "Crypto platform charged", date(2026, 3, 5), "Fake platform"),
        ]:
            session.add(
                Release(
                    release_number=number,
                    title=title,
                    published_on=day,
                    body=body,
                    url=f"https://www.sec.gov/{number}",
                    s3_key=f"raw/sec/{number}.html",
                )
            )
        session.flush()
        session.add(
            ReleaseAnalysis(
                release_id=1,
                summary="An adviser paid a penalty.",
                companies=["Example LLC"],
                topic="enforcement",
                severity="high",
                model="test",
                prompt_version=1,
                body_md5="x",
            )
        )
    return create_app().test_client()


def numbers(response):
    assert response.status_code == 200
    return [item["release_number"] for item in response.json["items"]]


def test_health(client):
    assert client.get("/health").json == {"status": "ok"}


def test_list_is_newest_first(client):
    assert numbers(client.get("/releases")) == ["2026-3", "2026-2", "2026-1"]


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"q": "CHARGED"}, ["2026-3", "2026-1"]),
        ({"q": "budget"}, ["2026-2"]),
        ({"q": "%"}, ["2026-1"]),  # a literal percent sign, not "match anything"
        ({"date_from": "2026-02-05"}, ["2026-3", "2026-2"]),
        ({"date_to": "2026-02-05"}, ["2026-2", "2026-1"]),
        ({"page": 2, "page_size": 2}, ["2026-1"]),
        ({"topic": "enforcement", "severity": "high"}, ["2026-1"]),
        ({"topic": "enforcement", "severity": "low"}, []),
    ],
)
def test_filters(client, params, expected):
    assert numbers(client.get("/releases", query_string=params)) == expected


def test_total_counts_all_matches_not_just_the_page(client):
    assert client.get("/releases?page_size=1").json["total"] == 3


@pytest.mark.parametrize(
    "query",
    [
        "page=0",
        "page_size=500",
        "date_from=soon",
        "typo=1",
        "topic=gossip",
        "date_from=2026-03-01&date_to=2026-01-01",
    ],
)
def test_bad_parameters_return_400(client, query):
    response = client.get(f"/releases?{query}")
    assert response.status_code == 400
    assert response.json["details"]


def test_get_one(client):
    assert client.get("/releases/2026-2").json["body"] == "Annual budget"


def test_get_missing_returns_404(client):
    assert client.get("/releases/2026-999").status_code == 404


def test_analysis_is_included_when_there_is_one(client):
    assert client.get("/releases/2026-1").json["analysis"] == {
        "summary": "An adviser paid a penalty.",
        "companies": ["Example LLC"],
        "topic": "enforcement",
        "severity": "high",
    }
    assert client.get("/releases/2026-2").json["analysis"] is None
