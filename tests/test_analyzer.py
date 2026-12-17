"""Uses the real Gemini library with a fake server behind it, so no key or quota is needed."""

import json
from datetime import date
from pathlib import Path

import httpx2
import pytest
from google.genai import errors
from sqlalchemy import select, update

from analyzer.gemini import AnalysisFailed, GeminiAnalyzer, QuotaReached
from analyzer.handler import analyze_pending
from shared.db import Release, ReleaseAnalysis, new_session

GOOD = {
    "summary": "Example Advisers LLC paid a penalty.",
    "companies": ["Example Advisers LLC"],
    "topic": "enforcement",
    "severity": "medium",
}


class FakeGemini:
    def __init__(self):
        self.replies = []  # used in order, then GOOD forever
        self.requests = []
        client = httpx2.Client(transport=httpx2.MockTransport(self.respond))
        self.analyzer = GeminiAnalyzer("test-key", "test-model", http_client=client)

    def respond(self, request):
        self.requests.append(json.loads(request.content))
        reply = self.replies.pop(0) if self.replies else GOOD
        if isinstance(reply, int):
            error = {"code": reply, "message": "fake error", "status": "ERROR"}
            return httpx2.Response(reply, json={"error": error})
        text = reply if isinstance(reply, str) else json.dumps(reply)
        content = {"role": "model", "parts": [{"text": text}]}
        return httpx2.Response(
            200, json={"candidates": [{"content": content, "finishReason": "STOP"}]}
        )


@pytest.fixture
def gemini(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    return FakeGemini()


@pytest.fixture
def releases(db):
    with new_session() as session, session.begin():
        for n in (1, 2, 3):
            session.add(
                Release(
                    release_number=f"2026-{n}",
                    title=f"Title {n}",
                    published_on=date(2026, 1, n),
                    body="Example Advisers LLC agreed to pay.",
                    url=f"https://www.sec.gov/{n}",
                    s3_key=f"raw/sec/2026-{n}.html",
                )
            )


def saved_numbers():
    with new_session() as session:
        query = select(Release.release_number).join(Release.analysis)
        return sorted(session.scalars(query))


def test_sends_text_and_format(gemini):
    gemini.analyzer.analyze("A title", "Example Advisers LLC agreed to pay.")
    sent = gemini.requests[0]
    assert "A title" in sent["contents"][0]["parts"][0]["text"]
    assert sent["generationConfig"]["responseMimeType"] == "application/json"
    assert "enforcement" in json.dumps(sent["generationConfig"])


def test_drops_companies_the_release_never_mentions(gemini):
    gemini.replies = [{**GOOD, "companies": ["example advisers llc", "Invented Corp", ""]}]
    result = gemini.analyzer.analyze("Title", "Example Advisers LLC agreed to pay.")
    assert result.companies == ["example advisers llc"]


@pytest.mark.parametrize(
    "reply",
    [
        "not json",
        "",
        {**GOOD, "topic": "gossip"},
        {**GOOD, "severity": "9"},
        {**GOOD, "summary": " "},
    ],
)
def test_rejects_answers_in_the_wrong_format(gemini, reply):
    gemini.replies = [reply]
    with pytest.raises(AnalysisFailed):
        gemini.analyzer.analyze("Title", "Body")


def test_retries_when_gemini_is_briefly_down(gemini):
    gemini.replies = [503, GOOD]
    assert gemini.analyzer.analyze("Title", "Body").topic == "enforcement"


def test_quota_error_is_not_retried(gemini):
    gemini.replies = [429]
    with pytest.raises(QuotaReached):
        gemini.analyzer.analyze("Title", "Body")
    assert len(gemini.requests) == 1


def test_each_release_is_analyzed_once(gemini, releases):
    assert analyze_pending(gemini.analyzer, 25, 0) == {"analyzed": 3, "failed": 0, "left": 0}
    assert analyze_pending(gemini.analyzer, 25, 0) == {"analyzed": 0, "failed": 0, "left": 0}
    assert len(gemini.requests) == 3


def test_changed_text_is_analyzed_again(gemini, releases):
    analyze_pending(gemini.analyzer, 25, 0)
    with new_session() as session, session.begin():
        session.execute(
            update(Release).where(Release.release_number == "2026-2").values(body="New text")
        )
    assert analyze_pending(gemini.analyzer, 25, 0)["analyzed"] == 1
    with new_session() as session:
        assert len(session.scalars(select(ReleaseAnalysis)).all()) == 3


def test_one_bad_answer_does_not_stop_the_rest(gemini, releases):
    gemini.replies = ["not json"]
    assert analyze_pending(gemini.analyzer, 25, 0) == {"analyzed": 2, "failed": 1, "left": 1}
    assert saved_numbers() == ["2026-1", "2026-2"]


def test_quota_stops_the_run_and_keeps_finished_work(gemini, releases):
    gemini.replies = [GOOD, 429]
    assert analyze_pending(gemini.analyzer, 25, 0) == {"analyzed": 1, "failed": 0, "left": 2}
    assert len(gemini.requests) == 2
    assert saved_numbers() == ["2026-3"]


def test_wrong_key_stops_the_run(gemini, releases):
    gemini.replies = [403]
    with pytest.raises(errors.ClientError):
        analyze_pending(gemini.analyzer, 25, 0)
    assert len(gemini.requests) == 1


def test_network_failure_is_handled_by_the_default_client(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda seconds: None)

    def no_network(self, request):
        raise httpx2.ConnectError("no network")

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", no_network)
    with pytest.raises(AnalysisFailed, match="unavailable"):
        GeminiAnalyzer("test-key", "test-model").analyze("Title", "Body")


def test_every_lambda_names_its_code_folder():
    # "aws cloudformation package" skips CodeUri under Globals and would upload an empty app
    template = (Path(__file__).parents[1] / "deploy" / "template.yaml").read_text()
    assert template.count("      CodeUri: ../build/lambda") == 3
