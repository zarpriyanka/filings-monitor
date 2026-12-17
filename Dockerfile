# One file, one image per part: docker compose picks the target it needs.
FROM python:3.13-slim AS base
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app
COPY requirements/ requirements/

FROM base AS api
RUN pip install --no-cache-dir -r requirements/api.txt
COPY shared/ shared/
COPY api/ api/
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "api.app:create_app()"]

FROM base AS processor
RUN pip install --no-cache-dir -r requirements/processor.txt
COPY shared/ shared/
COPY processor/ processor/
CMD ["python", "-m", "processor.handler"]

FROM base AS scraper
RUN pip install --no-cache-dir -r requirements/scraper.txt
COPY shared/ shared/
COPY scraper/ scraper/
CMD ["python", "-m", "scraper.handler"]

FROM base AS analyzer
RUN pip install --no-cache-dir -r requirements/analyzer.txt
COPY shared/ shared/
COPY analyzer/ analyzer/
CMD ["python", "-m", "analyzer.handler"]

FROM base AS tests
RUN pip install --no-cache-dir -r requirements/dev.txt
COPY . .
CMD ["sh", "-c", "ruff check . && pytest -v"]
