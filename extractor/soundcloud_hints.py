"""
Resolves a SoundCloud link to title/artist via the public oEmbed endpoint.
Runs on the Mac because SoundCloud 403s api-v2 from AWS; the matcher uses
these as hints when its own resolve fails (#40).
"""

import json
from urllib.parse import urlencode
from urllib.request import urlopen

from extractor.logging_setup import get_logger

log = get_logger(__name__)

OEMBED_URL = "https://soundcloud.com/oembed"
# Ingest rejects longer hints with a 400, which would halt the scan.
MAX_HINT_LEN = 300


def parse_oembed_title(title: str, author: str) -> tuple[str, str]:
    """oEmbed titles read "<track> by <author>"; uploaders often name the
    track "Artist - Title", which beats the uploader as the artist."""
    suffix = f" by {author}"
    if author and title.endswith(suffix):
        title = title[: -len(suffix)]
    artist, sep, track = title.partition(" - ")
    if sep and artist.strip() and track.strip():
        return track.strip(), artist.strip()
    return title.strip(), author


def fetch_hints(url: str, timeout: int = 10) -> dict:
    """{hintTitle, hintArtist} for a SoundCloud URL, or {} when oEmbed has
    nothing (deleted, private or embed-disabled tracks 404). The share is
    still pushed without hints rather than stalling the scan."""
    query = urlencode({"format": "json", "url": url})
    try:
        with urlopen(f"{OEMBED_URL}?{query}", timeout=timeout) as resp:
            data = json.load(resp)
    except (OSError, ValueError) as err:
        log.warning(f"SoundCloud oEmbed failed for {url}: {err}")
        return {}

    if not data.get("title"):
        return {}
    title, artist = parse_oembed_title(data["title"], data.get("author_name") or "")
    return {"hintTitle": title[:MAX_HINT_LEN], "hintArtist": artist[:MAX_HINT_LEN]}
