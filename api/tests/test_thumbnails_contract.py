"""The scrub-preview track: present in the contract, never in `subtitles`.

Both adapters received a storyboard and threw it away. AniKoto's MegaPlay player
lists it as a normal track whose kind starts with "thumb"; ZokoAnime names it in
`sprite_vtt` and also lists it among the subtitles, where it was skipped as
"not a subtitle". It is not a subtitle, and dropping it was why the player had no
preview while the Anivxa source did.

These tests pin the additive half of the change: the field exists, it is optional,
and every key the frontend already reads is untouched.
"""
from __future__ import annotations

import pytest

from ani_api.adapters.anikoto import _thumbnail_track
from ani_api.models import AudioInfo, StreamResponse, UrlLifetime, Validation

# The keys otakunaija-play and KumoriTV read today. Losing one of these is a
# breaking change, so the contract test asserts them by name.
FRONTEND_KEYS = [
    "request_id",
    "provider",
    "stream_type",
    "master_url",
    "proxied_master_url",
    "variants",
    "subtitles",
    "subtitle_count",
    "headers_required",
    "intro",
    "outro",
    "warnings",
    "mal",
    "audio",
]


def minimal_response(**overrides) -> StreamResponse:
    fields = dict(
        request_id="req-1",
        provider="anikoto",
        metadata_source="anikoto",
        anime_id="slug",
        episode_id="100",
        audio=AudioInfo(type="sub", declared="sub", verified=False),
        quality_requested="best",
        validation=Validation(first_segment_checked=True),
        url_lifetime=UrlLifetime(expiry_known=False),
    )
    fields.update(overrides)
    return StreamResponse(**fields)


def test_every_key_the_frontend_reads_is_still_there():
    model_fields = set(StreamResponse.model_fields)

    missing = [key for key in FRONTEND_KEYS if key not in model_fields]
    assert missing == [], f"the response lost keys the player reads: {missing}"


def test_thumbnails_vtt_is_optional_and_defaults_to_none():
    field = StreamResponse.model_fields["thumbnails_vtt"]

    assert field.default is None
    assert minimal_response().thumbnails_vtt is None


def test_a_sprite_is_carried_through_and_stays_out_of_subtitles():
    url = "https://hls.example/sprite.vtt"
    response = minimal_response(thumbnails_vtt=url)

    dumped = response.model_dump()

    assert dumped["thumbnails_vtt"] == url
    assert dumped["subtitles"] == [], "a sprite is not a subtitle track"
    assert dumped["subtitle_count"] == 0


def test_an_older_cached_payload_still_validates():
    # Cached payloads written before this field existed have no such key.
    payload = minimal_response().model_dump()
    payload.pop("thumbnails_vtt")

    assert StreamResponse(**payload).thumbnails_vtt is None


def test_the_anikoto_thumbnail_track_is_picked_out_of_the_caption_tracks():
    tracks = [
        {"file": "https://h/en.vtt", "kind": "captions", "label": "English"},
        {"file": "https://h/ar.vtt", "kind": "captions", "label": "Arabic"},
        {"file": "https://h/sprite.vtt", "kind": "thumbnails"},
    ]

    assert _thumbnail_track(tracks) == "https://h/sprite.vtt"


def test_an_episode_without_a_sprite_reports_none():
    tracks = [{"file": "https://h/en.vtt", "kind": "captions"}]

    assert _thumbnail_track(tracks) is None
    assert _thumbnail_track([]) is None


def test_a_track_without_a_file_is_ignored():
    tracks = [{"file": None, "kind": "thumbnails"}, {"file": "  ", "kind": "thumbnails"}]

    assert _thumbnail_track(tracks) is None


@pytest.mark.parametrize("kind", ["thumbnails", "thumb", "thumbs"])
def test_every_thumb_kind_spelling_counts(kind: str):
    assert _thumbnail_track([{"file": "https://h/s.vtt", "kind": kind}]) == "https://h/s.vtt"
