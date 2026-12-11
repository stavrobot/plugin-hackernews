#!/usr/bin/env -S uv run
# /// script
# dependencies = ["requests"]
# ///

import html
import json
import re
import sys
from datetime import datetime, timezone

import requests

SEARCH_BASE = "https://hn.algolia.com/api/v1"
HN_ITEM_URL = "https://news.ycombinator.com/item?id={}"

TYPE_TAGS = {
    "story": "story",
    "comment": "comment",
    "ask_hn": "ask_hn",
    "show_hn": "show_hn",
    "front_page": "front_page",
    "all": "(story,comment)",
}

LINK_RE = re.compile(r'<a\s[^>]*?href="([^"]*)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
PARAGRAPH_RE = re.compile(r"<p\s*/?>", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
BLANK_LINES_RE = re.compile(r"\n{3,}")


def replace_link(match: re.Match[str]) -> str:
    """Render an anchor as its label plus the URL in parentheses."""
    href = match.group(1)
    plain_href = html.unescape(href)
    label = match.group(2).strip()
    # HN stores the URL as the anchor text when it autolinks bare URLs, and
    # truncates long labels with an ellipsis. Repeating either adds noise.
    plain_label = html.unescape(label)
    if (
        not label
        or plain_label == plain_href
        or (plain_label.endswith("...") and plain_href.startswith(plain_label[:-3]))
    ):
        return href
    return f"{label} ({href})"


def html_to_text(raw: str | None) -> str:
    """Convert the small HTML subset HN allows into readable plain text."""
    if not raw:
        return ""
    # Strip tags before unescaping so text like "List<int>" (stored as
    # "List&lt;int&gt;") survives instead of being mistaken for a tag.
    text = LINK_RE.sub(replace_link, raw)
    text = PARAGRAPH_RE.sub("\n\n", text)
    text = TAG_RE.sub("", text)
    text = html.unescape(text)
    text = BLANK_LINES_RE.sub("\n\n", text)
    return text.strip()


def parse_timestamp(value: str, parameter: str) -> int:
    """Turn an ISO date or datetime into a Unix timestamp, assuming UTC."""
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise ValueError(
            f"Invalid {parameter} {value!r}: expected an ISO date (2024-01-31) or datetime."
        ) from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return int(parsed.timestamp())


def is_comment(hit: dict) -> bool:
    return "comment" in hit.get("_tags", [])


def format_hit(hit: dict) -> dict:
    item_id = int(hit["objectID"])
    if is_comment(hit):
        return {
            "id": item_id,
            "type": "comment",
            "author": hit.get("author"),
            "created_at": hit.get("created_at"),
            "text": html_to_text(hit.get("comment_text")),
            "story_id": hit.get("story_id"),
            "story_title": hit.get("story_title"),
            "parent_id": hit.get("parent_id"),
        }

    result = {
        "id": item_id,
        "type": "story",
        "author": hit.get("author"),
        "points": hit.get("points", 0),
        "created_at": hit.get("created_at"),
        "title": hit.get("title"),
        "url": hit.get("url"),
        "comment_count": hit.get("num_comments", 0),
        "hn_url": HN_ITEM_URL.format(item_id),
    }
    text = html_to_text(hit.get("story_text"))
    if text:
        result["text"] = text
    return result


def main() -> None:
    """Search Hacker News stories and comments via the Algolia API."""
    params = json.load(sys.stdin)

    search_type: str = params.get("type", "all")
    if search_type not in TYPE_TAGS:
        allowed = ", ".join(TYPE_TAGS)
        raise ValueError(f"Invalid type {search_type!r}: must be one of {allowed}.")

    sort: str = params.get("sort", "relevance")
    if sort not in ("relevance", "date"):
        raise ValueError(f"Invalid sort {sort!r}: must be one of relevance, date.")

    limit = params.get("limit", 20)
    limit = max(1, min(100, limit))
    page = params.get("page", 0)
    if page < 0:
        raise ValueError(f"Invalid page {page}: must be zero or greater.")

    tags = [TYPE_TAGS[search_type]]
    if params.get("author"):
        tags.append(f"author_{params['author']}")
    if params.get("story_id") is not None:
        tags.append(f"story_{params['story_id']}")

    # Algolia ANDs comma-separated numeric filters. Repeating the parameter
    # instead ORs them, which is not what any of these filters mean.
    numeric_filters = []
    if params.get("created_after"):
        timestamp = parse_timestamp(params["created_after"], "created_after")
        numeric_filters.append(f"created_at_i>={timestamp}")
    if params.get("created_before"):
        timestamp = parse_timestamp(params["created_before"], "created_before")
        numeric_filters.append(f"created_at_i<={timestamp}")
    if params.get("min_points") is not None:
        numeric_filters.append(f"points>={params['min_points']}")
    if params.get("min_comments") is not None:
        numeric_filters.append(f"num_comments>={params['min_comments']}")

    query_params: dict[str, str | int] = {
        "tags": ",".join(tags),
        "hitsPerPage": limit,
        "page": page,
    }
    if params.get("query"):
        query_params["query"] = params["query"]
    if numeric_filters:
        query_params["numericFilters"] = ",".join(numeric_filters)

    endpoint = "/search" if sort == "relevance" else "/search_by_date"
    response = requests.get(f"{SEARCH_BASE}{endpoint}", params=query_params, timeout=10)
    response.raise_for_status()
    data = response.json()

    json.dump(
        {
            "results": [format_hit(hit) for hit in data.get("hits", [])],
            "total": data.get("nbHits", 0),
            "page": page,
            "page_count": data.get("nbPages", 0),
        },
        sys.stdout,
    )


main()
