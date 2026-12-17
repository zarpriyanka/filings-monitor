"""Lambda 3: adds an AI summary and tags to releases that don't have them yet.

It runs on its own, so a Gemini problem never stops releases from being saved.
"""

import json
import logging
import time

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert

from analyzer.gemini import PROMPT_VERSION, AnalysisFailed, GeminiAnalyzer, QuotaReached
from shared.config import get_settings
from shared.db import Release, ReleaseAnalysis, new_session
from shared.schemas import Analysis

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
for noisy in ("httpx", "httpx2", "google_genai"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger("analyzer")
log.setLevel(logging.INFO)  # Lambda sets up logging first and hides INFO by default


def find_pending(limit: int) -> list:
    """Releases with no analysis, or whose text or prompt changed since the last one."""
    body_md5 = func.md5(Release.body)
    query = (
        select(Release.id, Release.release_number, Release.title, Release.body, body_md5)
        .outerjoin(Release.analysis)
        .where(
            or_(
                ReleaseAnalysis.release_id.is_(None),
                ReleaseAnalysis.prompt_version != PROMPT_VERSION,
                ReleaseAnalysis.body_md5 != body_md5,
            )
        )
        .order_by(Release.published_on.desc(), Release.id.desc())
        .limit(limit)
    )
    with new_session() as session:
        return session.execute(query).all()


def save_analysis(release_id: int, analysis: Analysis, model: str, body_md5: str) -> None:
    values = {
        **analysis.model_dump(),
        "model": model,
        "prompt_version": PROMPT_VERSION,
        "body_md5": body_md5,
    }
    with new_session() as session, session.begin():
        session.execute(
            insert(ReleaseAnalysis)
            .values(release_id=release_id, **values)
            .on_conflict_do_update(
                index_elements=[ReleaseAnalysis.release_id],
                set_={**values, "analyzed_at": func.now()},
            )
        )


def analyze_pending(analyzer: GeminiAnalyzer, limit: int, delay_seconds: float) -> dict[str, int]:
    pending = find_pending(limit)
    counts = {"analyzed": 0, "failed": 0, "left": len(pending)}
    for i, (release_id, number, title, body, body_md5) in enumerate(pending):
        if i:
            time.sleep(delay_seconds)  # stay under the free per-minute limit
        try:
            analysis = analyzer.analyze(title, body)
        except QuotaReached as err:
            log.warning("Gemini's free limit is reached. Run this again later. (%s)", err)
            break
        except AnalysisFailed as err:
            log.error("Could not analyze %s: %s", number, err)
            counts["failed"] += 1
            continue
        save_analysis(release_id, analysis, analyzer.model, body_md5)
        log.info("Analyzed %s: %s, %s", number, analysis.topic, analysis.severity)
        counts["analyzed"] += 1
        counts["left"] -= 1
    return counts


def lambda_handler(event, context):
    settings = get_settings()
    api_key = settings.gemini_api_key.get_secret_value()
    if not api_key:
        raise ValueError("Set GEMINI_API_KEY in .env")
    analyzer = GeminiAnalyzer(api_key, settings.gemini_model)
    return analyze_pending(analyzer, settings.max_analyses, settings.analysis_delay_seconds)


if __name__ == "__main__":
    print(json.dumps(lambda_handler({}, None)))
