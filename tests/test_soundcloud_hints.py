import io
import json
from urllib.error import HTTPError

import pytest

from extractor import soundcloud_hints
from extractor.soundcloud_hints import fetch_hints, parse_oembed_title


@pytest.mark.parametrize(
    ("title", "author", "expected"),
    [
        ("Chris Lorenzo - In This Bih (YDG Remix) by YDG", "YDG", ("In This Bih (YDG Remix)", "Chris Lorenzo")),
        (
            "Dom Dolla - New York I Missed You - Ronee Remix by roneelive",
            "roneelive",
            ("New York I Missed You - Ronee Remix", "Dom Dolla"),
        ),
        ("Future Funk Radio Vol. 1 by GRiZ", "GRiZ", ("Future Funk Radio Vol. 1", "GRiZ")),
        ("Stand By Me by Ben E. King Fan", "Ben E. King Fan", ("Stand By Me", "Ben E. King Fan")),
        ("- Untitled by someone", "someone", ("- Untitled", "someone")),
    ],
)
def test_parse_oembed_title(title, author, expected):
    assert parse_oembed_title(title, author) == expected


def _fake_urlopen(payload):
    def fake(url, timeout):
        fake.url = url
        return io.BytesIO(json.dumps(payload).encode())

    return fake


def test_fetch_hints_queries_oembed_and_parses(monkeypatch):
    fake = _fake_urlopen({"title": "Chris Lorenzo - In This Bih (YDG Remix) by YDG", "author_name": "YDG"})
    monkeypatch.setattr(soundcloud_hints, "urlopen", fake)

    hints = fetch_hints("https://on.soundcloud.com/abc")

    assert hints == {"hintTitle": "In This Bih (YDG Remix)", "hintArtist": "Chris Lorenzo"}
    assert "url=https%3A%2F%2Fon.soundcloud.com%2Fabc" in fake.url


def test_fetch_hints_truncates_to_ingest_limit(monkeypatch):
    monkeypatch.setattr(soundcloud_hints, "urlopen", _fake_urlopen({"title": "x" * 500, "author_name": "a"}))

    assert len(fetch_hints("https://soundcloud.com/a/b")["hintTitle"]) == 300


def test_fetch_hints_404_returns_empty(monkeypatch):
    def not_found(url, timeout):
        raise HTTPError(url, 404, "Not Found", {}, None)

    monkeypatch.setattr(soundcloud_hints, "urlopen", not_found)

    assert fetch_hints("https://on.soundcloud.com/deleted") == {}


def test_fetch_hints_bad_json_returns_empty(monkeypatch):
    monkeypatch.setattr(soundcloud_hints, "urlopen", lambda url, timeout: io.BytesIO(b"<html>"))

    assert fetch_hints("https://on.soundcloud.com/abc") == {}
