# Hackernews plugin

Search Hacker News, read stories and their discussions, and submit stories. Search and discussions come from the public [Algolia HN Search API](https://hn.algolia.com/api), the front page and the rank order of replies from the [official HN API](https://github.com/HackerNews/API).

This plugin also includes a user-analysis tool powered by OpenAI.

## Installation

Ask Stavrobot to install https://github.com/stavrobot/plugin-hackernews.git.

## Tools

### `get_front_page`

Fetch the top stories from the Hacker News front page. Returns title, URL, author, score, comment count, and timestamp for each story.

**Parameters:**

- `limit` (integer, optional): Number of stories to fetch (1–500). Defaults to 30.

### `search`

Search Hacker News stories and comments. Returns the author and date of each result, plus the title, URL, points and comment count for stories, or the text and parent story for comments.

**Parameters (all optional):**

- `query` (string): The text to search for.
- `type` (string): `story`, `comment`, `ask_hn`, `show_hn`, `front_page` or `all`. Defaults to `all`.
- `sort` (string): `relevance` or `date`. Defaults to `relevance`.
- `author` (string): Only results by this user.
- `created_after`, `created_before` (string): ISO dates that limit the results to a time range.
- `min_points`, `min_comments` (integer): Minimum points or comment count.
- `story_id` (integer): Only search within this story's discussion.
- `limit` (integer): Results per page (1–100). Defaults to 20.
- `page` (integer): Page number, starting at 0.

### `get_item`

Fetch a story or a comment by ID, with the replies below it. Direct replies come in Hacker News rank order, deeper replies oldest first. Each reply says how many replies are below it, at all depths, so the agent can fetch the busy sub-threads next.

**Parameters:**

- `id` (integer, required): The story or comment ID.
- `depth` (integer, optional): How many levels of replies to return (1–3). Defaults to 1.
- `max_comments` (integer, optional): The most replies to return in total (1–500). Defaults to 200.

### `stalk`

Analyze a Hacker News user's comment history with OpenAI to answer a question about them.

**Parameters:**

- `username` (string, required): The Hacker News username to analyze.
- `question` (string, required): The question to answer about the user.
- `max_comments` (integer, optional): Maximum number of comments to analyze (1–2000). Defaults to 600.

### `submit_story`

Submit a story (link post or text post) to Hacker News on behalf of the configured user.
Requires the `cookie` config value to be set (see Configuration below).

**Parameters:**

- `title` (string, required): The title of the story.
- `url` (string, optional): The URL to submit. At least one of `url` or `text` must be provided.
- `text` (string, optional): Body text for a text post. Can be combined with a URL.

**Returns:** `{ "id": <item id>, "url": "https://news.ycombinator.com/item?id=<id>" }`

## Approvals

On a Stavrobot version that supports tool approvals, `submit_story` needs your approval for every call, because it posts publicly under your account. When the agent calls it, the story is not submitted until you approve, and Stavrobot sends you an approval request. You can approve that one call, or allow the tool as a whole for 1 hour, for 1 day, or always. You can see and revoke approvals on the `/approvals` page of the web interface.

The other tools need no approval.

Older Stavrobot versions ignore this setting and submit stories without asking.

## Configuration

- `api_key` (required): OpenAI API key used by the `stalk` tool.
- `model` (optional): OpenAI model for analysis. Defaults to `gpt-5.2`.
- `cookie` (optional): Value of the HN `user` cookie. Required only for `submit_story`.

### Obtaining the HN `user` cookie

1. Log in to [news.ycombinator.com](https://news.ycombinator.com) in your browser.
2. Open DevTools (F12) → **Application** tab → **Cookies** → `https://news.ycombinator.com`.
3. Find the cookie named `user` and copy its **Value** (a long alphanumeric string).
4. Set that value as `cookie` in the plugin configuration.

The `user` cookie is long-lived but will be invalidated if you log out of HN.
If `submit_story` reports an invalid or expired cookie, repeat the steps above to get a fresh value.
