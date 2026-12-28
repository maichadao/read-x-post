#!/usr/bin/env python3
"""Read public X posts and article bodies using FxTwitter API v2."""

import argparse
import json
import re
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

API_BASE = "https://api.fxtwitter.com/2/status/"
HOSTS = {
    "x.com", "www.x.com", "twitter.com", "www.twitter.com",
    "mobile.twitter.com", "fxtwitter.com", "fixupx.com",
}
MAX_BYTES = 8 * 1024 * 1024


class ReadError(Exception):
    """The requested public post could not be reliably retrieved."""


class NoRedirect(HTTPRedirectHandler):
    """Keep requests on the documented HTTPS API endpoint."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open(request: Request):
    return build_opener(NoRedirect()).open(request, timeout=20)


def post_id_from_url(url: str) -> str:
    """Extract a status ID from a supported public X post URL."""
    try:
        parsed = urlsplit(url.strip())
    except ValueError as exc:
        raise ReadError("Invalid post URL.") from exc
    if (parsed.scheme not in {"http", "https"}
            or parsed.hostname not in HOSTS
            or parsed.username is not None
            or parsed.password is not None):
        raise ReadError("Expected an X/Twitter status URL.")
    if "/article/" in parsed.path and "/status/" not in parsed.path:
        raise ReadError(
            "This is a direct article ID, not a post ID. Use the public "
            "sharing post's /status/<id> URL."
        )
    match = re.fullmatch(
        r"/(?:[A-Za-z0-9_]+/status|i/web/status)/([0-9]{1,20})"
        r"(?:/(?:photo|video)/[0-9]+)?/?",
        parsed.path,
    )
    if not match:
        raise ReadError("Expected an X post URL containing /status/<numeric-id>.")
    return match.group(1)


def _article_data(article: dict) -> dict:
    """Preserve article blocks, entities, and media without guessing missing text."""
    content = article.get("content")
    content = content if isinstance(content, dict) else {}
    blocks = content.get("blocks")
    blocks = blocks if isinstance(blocks, list) else []
    paragraphs = [
        block["text"].strip()
        for block in blocks
        if isinstance(block, dict)
        and isinstance(block.get("text"), str)
        and block["text"].strip()
    ]
    entities = content.get("entityMap")
    if isinstance(entities, dict):
        entries = list(entities.values())
    elif isinstance(entities, list):
        entries = [entry.get("value", {}) for entry in entities
                   if isinstance(entry, dict)]
    else:
        entries = []
    markdown = []
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("type") != "MARKDOWN":
            continue
        data = entry.get("data")
        if isinstance(data, dict) and isinstance(data.get("markdown"), str):
            if data["markdown"].strip():
                markdown.append(data["markdown"])
    result = {
        key: article.get(key) for key in (
            "id", "title", "preview_text", "created_at", "modified_at",
            "cover_media", "media_entities",
        )
    }
    result.update({
        "body_status": "body_available" if paragraphs or markdown else "preview_only",
        "text": "\n\n".join(paragraphs),
        "markdown_entities": markdown,
        "content": content,
    })
    return result


def _normalize(data: Any, post_id: str) -> dict:
    if not isinstance(data, dict):
        raise ReadError("Unexpected API response structure.")
    code = data.get("code")
    if code != 200:
        if code == 429:
            raise ReadError("FxTwitter rate limit (429). Wait before trying again.")
        raise ReadError(f"FxTwitter API returned an error (code {code if isinstance(code, int) else 'unknown'}).")
    status = data.get("status")
    if not isinstance(status, dict) or status.get("type") != "status":
        raise ReadError("Post is unavailable, private, deleted, or not a valid status.")
    if status.get("id") != post_id:
        raise ReadError("Returned post ID does not match the requested ID.")
    article = status.get("article")
    source = f"https://x.com/i/web/status/{post_id}"
    source_url = status.get("url")
    if isinstance(source_url, str):
        try:
            if post_id_from_url(source_url) == post_id:
                source = source_url.split("?", 1)[0].split("#", 1)[0]
        except ReadError:
            pass
    author = status.get("author")
    author = author if isinstance(author, dict) else {}
    return {
        "id": post_id,
        "kind": "article" if isinstance(article, dict) else "post",
        "url": source,
        "provider": "FxTwitter API v2",
        "author": {key: author.get(key) for key in (
            "id", "name", "screen_name", "url"
        )},
        "created_at": status.get("created_at"),
        "text": status.get("text"),
        "metrics": {key: status.get(key) for key in (
            "likes", "reposts", "replies", "quotes", "views", "bookmarks"
        )},
        "media": status.get("media"),
        "quote": status.get("quote"),
        "article": _article_data(article) if isinstance(article, dict) else None,
    }


def read_x_post(url: str) -> dict:
    """Retrieve a public X post by its status URL using the read-only API.

    Args:
        url: Public X or Twitter status link, including an article's share post.

    Returns:
        Structured post metadata and article body data, when available.

    Raises:
        ReadError: Invalid link, upstream failure, or inconsistent response.
    """
    post_id = post_id_from_url(url)
    request = Request(API_BASE + post_id, headers={
        "Accept": "application/json",
        "User-Agent": "read-x-post-skill/1.0",
    })
    try:
        with _open(request) as response:
            body = response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        exc.close()
        if exc.code == 429:
            detail = " Wait before retrying."
            retry_after = (exc.headers or {}).get("Retry-After", "")
            if retry_after.isdigit():
                detail = f" Retry-After: {retry_after} seconds."
            raise ReadError(f"FxTwitter HTTP 429 (rate limited).{detail}") from exc
        raise ReadError(f"FxTwitter HTTP {exc.code}; post unavailable or upstream error.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ReadError("Unable to reach FxTwitter; check network and retry later.") from exc

    if len(body) > MAX_BYTES:
        raise ReadError("API response exceeds the 8 MiB limit.")
    try:
        data = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise ReadError("FxTwitter did not return valid JSON.") from exc
    return _normalize(data, post_id)


def main() -> int:
    """Print structured JSON to stdout, or an error to stderr."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Public X/Twitter status URL")
    args = parser.parse_args()
    try:
        result = read_x_post(args.url)
    except ReadError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
