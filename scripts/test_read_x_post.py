"""Offline tests for the FxTwitter reader's input, output, and errors."""
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import read_x_post as reader


URL = "https://x.com/example/status/1234567890123456789?s=46"
ID = "1234567890123456789"


def payload(**extra):
    status = {
        "type": "status", "id": ID,
        "url": f"https://twitter.com/example/status/{ID}",
        "text": "Ordinary post", "author": {"screen_name": "example"},
        "created_at": "2026-12-28", "likes": 7,
    }
    status.update(extra)
    return {"code": 200, "status": status}


class ReaderTests(unittest.TestCase):
    def fetch(self, result, url=URL):
        with patch.object(reader, "_open", return_value=io.BytesIO(
                json.dumps(result).encode())) as request:
            value = reader.read_x_post(url)
        self.assertEqual(request.call_args.args[0].full_url,
                         f"https://api.fxtwitter.com/2/status/{ID}")
        return value

    def test_normal_post(self):
        value = self.fetch(payload())
        self.assertEqual(value["id"], ID)
        self.assertEqual(value["kind"], "post")
        self.assertEqual(value["text"], "Ordinary post")
        self.assertEqual(value["author"]["screen_name"], "example")
        self.assertEqual(value["metrics"]["likes"], 7)

    def test_article_preserves_text_and_entities(self):
        content = {
            "blocks": [
                {"type": "header-one", "text": "Heading"},
                {"type": "unstyled", "text": "正文与示例"},
                {"type": "atomic", "text": " ", "entityRanges": [
                    {"key": 0, "offset": 0, "length": 1}]},
            ],
            "entityMap": [{"key": "0", "value": {
                "type": "MARKDOWN", "data": {"markdown": "more content"}}}],
        }
        value = self.fetch(payload(article={
            "id": "999", "title": "Article", "preview_text": "Preview",
            "content": content,
            "media_entities": [{"id": "photo"}],
        }))
        self.assertEqual(value["kind"], "article")
        article = value["article"]
        self.assertEqual(article["body_status"], "body_available")
        self.assertEqual(article["text"], "Heading\n\n正文与示例")
        self.assertEqual(article["content"], content)
        self.assertEqual(article["media_entities"], [{"id": "photo"}])

    def test_preview_only(self):
        value = self.fetch(payload(article={
            "title": "Preview", "preview_text": "Teaser",
            "content": {"blocks": [], "entityMap": []},
        }))
        self.assertEqual(value["article"]["body_status"], "preview_only")
        self.assertEqual(value["article"]["text"], "")

    def test_markdown_only_article(self):
        value = self.fetch(payload(article={
            "title": "Markdown",
            "content": {"blocks": [], "entityMap": [{"key": "0", "value": {
                "type": "MARKDOWN", "data": {"markdown": "Real body"}}}]},
        }))
        self.assertEqual(value["article"]["body_status"], "body_available")
        self.assertEqual(value["article"]["markdown_entities"], ["Real body"])

    def test_host_and_direct_article_rejected_without_network(self):
        with patch.object(reader, "_open") as request:
            for url in ("https://evil.example/x.com/status/1",
                        "https://x.com@evil.example/status/1",
                        "https://x.com/i/article/456",
                        "file:///tmp/status/123",
                        "https://x.com/example/status/notnumeric"):
                with self.subTest(url=url), self.assertRaises(reader.ReadError):
                    reader.read_x_post(url)
            request.assert_not_called()

    def test_other_supported_link(self):
        value = self.fetch(payload(), f"https://twitter.com/i/web/status/{ID}")
        self.assertEqual(value["id"], ID)

    def test_mismatched_id(self):
        with self.assertRaises(reader.ReadError):
            self.fetch(payload(id="19"))

    def test_tombstone(self):
        with self.assertRaises(reader.ReadError):
            self.fetch({"code": 200, "status": {"type": "tombstone",
                                                "reason": "private"}})

    def test_upstream_error_in_http_200(self):
        with self.assertRaises(reader.ReadError):
            self.fetch({"code": 429, "message": "rate limited"})

    def test_http_rate_limit(self):
        exc = HTTPError("https://api.fxtwitter.com", 429,
                        "Too Many Requests", {"Retry-After": "30"}, None)
        with patch.object(reader, "_open", side_effect=exc):
            with self.assertRaisesRegex(reader.ReadError, "429"):
                reader.read_x_post(URL)

    def test_network_failure(self):
        with patch.object(reader, "_open", side_effect=URLError("offline")):
            with self.assertRaises(reader.ReadError):
                reader.read_x_post(URL)

    def test_invalid_json(self):
        with patch.object(reader, "_open", return_value=io.BytesIO(b"<html>")):
            with self.assertRaises(reader.ReadError):
                reader.read_x_post(URL)


if __name__ == "__main__":
    unittest.main()
