# Filings Monitor

Collects SEC press releases, stores the raw pages, uses Gemini to summarize and tag them, and
serves them through a searchable REST API.

```
SEC RSS feed + pages -> scraper (httpx) -> S3 -> processor -> PostgreSQL -> Flask API
                                                             ^
                                                  analyzer (Gemini)
```

The scraper, processor and analyzer are written as AWS Lambda handlers. Locally they run as
Docker Compose jobs, with [moto](https://github.com/getmoto/moto) standing in for S3.

## Run it

You need Docker Desktop.

```bash
cp .env.example .env          # then add your email and a Gemini API key
docker compose up -d --build  # Postgres, local S3 and the API
docker compose run --rm --build scraper
docker compose run --rm --build processor
docker compose run --rm --build analyzer
```

Open http://localhost:8000.

Stop with `docker compose down`. Add `-v` to delete the saved data too.

## API

| Endpoint | Returns |
|---|---|
| `GET /health` | API and database status |
| `GET /releases` | Newest first. Filters: `q`, `date_from`, `date_to`, `topic`, `severity`, `page`, `page_size` |
| `GET /releases/<number>` | One release with its full text |

```bash
curl "http://localhost:8000/releases?q=crypto&date_from=2026-01-01"
```

## Tests

```bash
docker compose run --rm --build tests
```

Tests use sample pages, a mocked S3, a fake Gemini, and a separate
Postgres database. They never contact the SEC, AWS or Google.

## Design notes

- **Raw pages are kept.** If the parser changes, pages can be reprocessed without scraping again.
- **Reruns are safe.** The scraper skips pages it has, and the processor updates rather than duplicates.
- **AI output is checked.** Answers must match a fixed format, and any company the release never
  mentions is dropped. Summaries and tags are AI-generated, so check the linked release.
- **AI costs are capped.** Each release is analyzed once, and again only if its text or the prompt
  changes. Runs are limited to 25 releases and stop when the free quota runs out.
- **Official feed first.** The SEC refuses automated browsers but accepts identified requests, so new
  releases come from its RSS feed and each page is fetched with a plain HTTP request.
- **Polite scraping.** It identifies itself, waits one second between pages, and reads only the newest releases.
