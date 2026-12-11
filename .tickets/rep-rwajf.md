---
id: rep-rwajf
status: closed
deps: []
links: []
created: 2026-12-11T11:57:51Z
type: task
priority: 2
assignee: Stavros Korokithakis
---
# Add search tool

Objective: new tool search/ (search/manifest.json + search/run.py, executable, uv shebang, dependency: requests) that searches HN stories and comments via Algolia's public HN Search API (https://hn.algolia.com/api/v1/search and /search_by_date). Follow the existing tools' style (get_front_page/run.py) and coder PLUGIN.md rules: JSON on stdin, JSON on stdout, 30s timeout.

Parameters (all optional):
- query (string)
- type (string): one of story, comment, ask_hn, show_hn, front_page, all. Default all. Maps to Algolia tags; all = (story,comment).
- sort (string): relevance (default, /search) or date (/search_by_date).
- author (string): tag author_<name>.
- created_after, created_before (string, ISO date or datetime): numericFilters on created_at_i.
- min_points, min_comments (integer): numericFilters on points / num_comments.
- story_id (integer): tag story_<id>, search only within one thread.
- limit (integer, default 20, clamp 1-100): hitsPerPage.
- page (integer, default 0).
Reject invalid enum values with a clear error.

Output: {results: [...], total: nbHits, page, page_count}. Each result: id, type (story or comment), author, points, created_at (ISO). Stories add: title, url, text, comment_count, hn_url. Comments add: text, story_id, story_title, parent_id. Omit Algolia noise (_highlightResult, _tags, children, etc).

HTML in text fields (story_text, comment_text) must be converted to plain text with the stdlib (html.unescape, <p> to blank line, strip tags, keep link hrefs readable). Keep this helper small; it will be duplicated in get_item (tools are self-contained scripts, no shared module).

Non-goals: README/manifest docs (architect does those), caching, retries, LLM summarisation.

## Acceptance Criteria

ready for implementation

