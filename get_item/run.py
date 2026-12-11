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

ALGOLIA_ITEM_URL = "https://hn.algolia.com/api/v1/items/{item_id}"
HN_ITEM_URL = "https://hacker-news.firebaseio.com/v0/item/{item_id}.json"
HN_PAGE_URL = "https://news.ycombinator.com/item?id={item_id}"
ALGOLIA_TIMEOUT = 20
HN_API_TIMEOUT = 5

LINK_RE = re.compile(
    r'<a\s[^>]*?href="([^"]*)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL
)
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


def created_at(node: dict) -> str:
    return datetime.fromtimestamp(node["created_at_i"], tz=timezone.utc).isoformat()


def is_deleted(node: dict) -> bool:
    return not node.get("text") and not node.get("author")


def format_item(node: dict) -> dict:
    item = {
        "id": node["id"],
        "type": node.get("type"),
        "author": node.get("author"),
        "created_at": created_at(node),
    }
    text = html_to_text(node.get("text"))
    if text:
        item["text"] = text
    item["hn_url"] = HN_PAGE_URL.format(item_id=node["id"])
    if node.get("type") == "comment":
        item["parent_id"] = node.get("parent_id")
        item["story_id"] = node.get("story_id")
    else:
        item["title"] = node.get("title")
        item["url"] = node.get("url")
        item["points"] = node.get("points")
    return item


def format_comment(node: dict, depth: int, reply_count: int) -> dict:
    return {
        "id": node["id"],
        "parent_id": node.get("parent_id"),
        "depth": depth,
        "author": node.get("author"),
        "created_at": created_at(node),
        "text": html_to_text(node.get("text")),
        "reply_count": reply_count,
    }


def count_replies(node: dict, counts: dict[int, int]) -> int:
    """Count non-deleted descendants and record the count for every node."""
    total = 0
    for child in node.get("children") or []:
        descendants = count_replies(child, counts)
        counts[child["id"]] = descendants
        total += descendants + (0 if is_deleted(child) else 1)
    return total


def order_direct_children(root: dict, ranked_ids: list[int]) -> list[dict]:
    """Order the root's children by HN rank, falling back to Algolia's order."""
    children = {child["id"]: child for child in root.get("children") or []}
    ordered = [children.pop(item_id) for item_id in ranked_ids if item_id in children]
    # Algolia drops some comments the official API still lists as kids, and in
    # rare cases has children the official API omits, so anything left over is
    # appended rather than discarded.
    ordered.extend(children.values())
    return ordered


def collect_comments(
    children: list[dict],
    depth: int,
    max_depth: int,
    max_comments: int,
    counts: dict[int, int],
    comments: list[dict],
) -> None:
    """Walk the tree depth-first pre-order, collecting visible comments."""
    for child in children:
        if len(comments) >= max_comments:
            return
        if not is_deleted(child):
            comments.append(format_comment(child, depth, counts[child["id"]]))
        if len(comments) >= max_comments:
            return
        if depth < max_depth:
            collect_comments(
                child.get("children") or [],
                depth + 1,
                max_depth,
                max_comments,
                counts,
                comments,
            )


def main() -> None:
    """Fetch one HN item and a bounded slice of its comment tree."""
    params = json.load(sys.stdin)

    if "id" not in params:
        raise ValueError("Missing required parameter: 'id'.")
    item_id = params["id"]
    if not isinstance(item_id, int) or isinstance(item_id, bool):
        raise ValueError(f"'id' must be an integer, got {item_id!r}.")

    max_depth = max(1, min(3, params.get("depth", 1)))
    max_comments = max(1, min(500, params.get("max_comments", 200)))

    response = requests.get(
        ALGOLIA_ITEM_URL.format(item_id=item_id), timeout=ALGOLIA_TIMEOUT
    )
    if response.status_code == 404:
        raise ValueError(f"No such Hacker News item: {item_id}.")
    response.raise_for_status()
    root = response.json()

    ranked_response = requests.get(
        HN_ITEM_URL.format(item_id=item_id), timeout=HN_API_TIMEOUT
    )
    ranked_response.raise_for_status()
    ranked_item = ranked_response.json() or {}

    counts: dict[int, int] = {}
    total_comments = count_replies(root, counts)

    comments: list[dict] = []
    collect_comments(
        order_direct_children(root, ranked_item.get("kids") or []),
        depth=1,
        max_depth=max_depth,
        max_comments=max_comments,
        counts=counts,
        comments=comments,
    )

    json.dump(
        {
            "item": format_item(root),
            "comments": comments,
            "total_comments": total_comments,
            "returned_comments": len(comments),
        },
        sys.stdout,
    )


main()
