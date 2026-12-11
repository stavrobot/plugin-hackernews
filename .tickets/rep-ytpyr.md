---
id: rep-ytpyr
status: closed
deps: []
links: []
created: 2026-12-11T11:57:51Z
type: task
priority: 2
assignee: Stavros Korokithakis
---
# Add get_item tool

Objective: new tool get_item/ (get_item/manifest.json + get_item/run.py, executable, uv shebang, dependency: requests) that fetches one HN story or comment by id plus a bounded slice of its comment tree. Follow the existing tools' style and coder PLUGIN.md rules (30s timeout).

Parameters:
- id (integer, required)
- depth (integer, default 1, clamp 1-3): levels of replies to return.
- max_comments (integer, default 200, clamp 1-500): total comments returned across all levels.

Data sources (two requests per call):
- Algolia https://hn.algolia.com/api/v1/items/<id> returns the full nested tree in one request, but children are oldest first.
- Official API https://hacker-news.firebaseio.com/v0/item/<id>.json gives kids in HN rank order. Use it only to order the direct children. Deeper levels stay in Algolia (oldest first) order.

Traversal: depth-first pre-order. Each direct child, in rank order, followed by its subtree down to depth, then the next direct child. Stop at max_comments.

Output: {item: {...}, comments: [...], total_comments, returned_comments}.
- item: id, type, author, created_at (ISO), text; for stories also title, url, points; for comments also parent_id, story_id. Include hn_url.
- comments: flat list, each: id, parent_id, depth (1 = direct child), author, created_at, text, reply_count (number of non-deleted descendants at all depths, from the Algolia tree).
- total_comments: all non-deleted comments in the item's full subtree.
Deleted/dead comments (no text and no author in Algolia) are skipped, but their replies are kept: they are still walked, and keep their real parent_id; their depth is their real depth.
Item ids that do not exist: Algolia returns 404; fail with a clear error.

HTML in text fields must be converted to plain text with the stdlib (html.unescape, <p> to blank line, strip tags, keep link hrefs readable). Same small helper as in search/run.py (duplicated on purpose; tools are self-contained scripts).

Non-goals: ranking below the first level, README/manifest docs (architect does those), caching, retries, LLM summarisation.

## Acceptance Criteria

ready for implementation

