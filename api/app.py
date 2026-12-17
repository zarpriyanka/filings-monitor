"""REST API over the saved releases."""

from flask import Flask, jsonify, render_template, request
from pydantic import ValidationError
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import joinedload

from shared.db import Release, ReleaseAnalysis, new_session
from shared.schemas import ReleaseDetail, ReleaseQuery, ReleaseSummary


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/health")
    def health():
        with new_session() as session:
            session.execute(text("SELECT 1"))
        return jsonify(status="ok")

    @app.get("/releases")
    def list_releases():
        query = ReleaseQuery.model_validate(request.args.to_dict())

        filters = []
        if query.q:
            # autoescape: a % or _ typed by the user is matched literally
            filters.append(
                or_(
                    Release.title.icontains(query.q, autoescape=True),
                    Release.body.icontains(query.q, autoescape=True),
                )
            )
        if query.date_from:
            filters.append(Release.published_on >= query.date_from)
        if query.date_to:
            filters.append(Release.published_on <= query.date_to)
        if query.topic:
            filters.append(Release.analysis.has(ReleaseAnalysis.topic == query.topic))
        if query.severity:
            filters.append(Release.analysis.has(ReleaseAnalysis.severity == query.severity))

        with new_session() as session:
            total = session.scalar(select(func.count()).select_from(Release).where(*filters))
            rows = session.scalars(
                select(Release)
                .options(joinedload(Release.analysis))
                .where(*filters)
                .order_by(Release.published_on.desc(), Release.id.desc())
                .limit(query.page_size)
                .offset((query.page - 1) * query.page_size)
            ).all()
            items = [ReleaseSummary.model_validate(r).model_dump(mode="json") for r in rows]
        return jsonify(items=items, total=total, page=query.page, page_size=query.page_size)

    @app.get("/releases/<release_number>")
    def get_release(release_number: str):
        with new_session() as session:
            row = session.scalar(select(Release).where(Release.release_number == release_number))
            if row is None:
                return jsonify(error="Release not found"), 404
            return jsonify(ReleaseDetail.model_validate(row).model_dump(mode="json"))

    @app.errorhandler(ValidationError)
    def bad_request(err: ValidationError):
        details = [
            {"field": ".".join(map(str, e["loc"])) or "query", "message": e["msg"]}
            for e in err.errors()
        ]
        return jsonify(error="Invalid query parameters", details=details), 400

    return app
