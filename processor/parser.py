"""Turns a raw SEC press release page into clean fields."""

from bs4 import BeautifulSoup

from shared.schemas import ParsedRelease


class ParseError(Exception):
    pass


def clean(text: str) -> str:
    return " ".join(text.split())


def parse_release(html: str, metadata: dict[str, str], s3_key: str) -> ParsedRelease:
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.select_one("main h1")
    if heading is None:
        raise ParseError("No headline found")

    lines = []
    for tag in heading.find_all_next(["p", "li"]):
        text = clean(tag.get_text())
        # The SEC ends a release with ###. The rest is footer and links.
        if text == "###" or text.startswith("Last Reviewed or Updated"):
            break
        if tag.find_parent(["nav", "aside", "footer"]) or tag.find_parent("li"):
            continue
        if text and text != "For Immediate Release":
            lines.append(text)
    if not lines:
        raise ParseError("No body text found")

    # Validation happens here: Pydantic raises if a field is missing or malformed.
    return ParsedRelease(
        release_number=metadata.get("release-number", ""),
        title=clean(heading.get_text()),
        published_on=metadata.get("published-on", ""),
        url=metadata.get("source-url", ""),
        body="\n\n".join(lines),
        s3_key=s3_key,
    )
