"""stats/v1.1 export for the producer (T38, T39) from recorded answers; no tokens, no network."""

import datetime as dt
import json
from pathlib import Path

import httpx
import jsonschema
import pytest

from beekeeper.stats import StatsError, YouTube, export, match

FIXTURES = Path(__file__).parent / "fixtures/stats"
ANSWERS = json.loads((FIXTURES / "answers.json").read_text("utf-8"))
# Copy of the producer's contract (schemchuk/producer schema/stats.v1.1.json at 9b2c329,
# see README there).
SCHEMA = json.loads((FIXTURES / "stats.v1.1.json").read_text("utf-8"))
NOW = dt.datetime(2026, 12, 4, 6, 30, tzinfo=dt.UTC)
SPOKEN = "Jede Woche dasselbe Formular"


class Recorded:
    def __init__(self, fail_analytics: bool = False):
        self.requests: list[httpx.Request] = []
        self.fail_analytics = fail_analytics

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        params = request.url.params
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json=ANSWERS["token"])
        if request.url.path.endswith("/playlistItems"):
            assert params["playlistId"] == "UUBitajaLEkWktRwP3-_3UfA"
            return httpx.Response(200, json=ANSWERS["uploads"])
        if request.url.path.endswith("/reports"):
            if self.fail_analytics:
                return httpx.Response(403, json={"error": "secret detail"})
            video = params["filters"].removeprefix("video==")
            kind = {"video": "totals", "insightTrafficSourceType": "traffic"}.get(
                params["dimensions"], "curve"
            )
            return httpx.Response(200, json=ANSWERS[kind][video])
        return httpx.Response(404)


def _episode(root: Path, name: str, first_line: str, timeline: bool = True) -> None:
    out = root / "out" / name
    out.mkdir(parents=True)
    (out / "post_de.txt").write_text(f"{first_line}\n\nMehr Text.\n", encoding="utf-8")
    if timeline:
        lines = [
            {"index": 0, "who": None, "start": 15, "end": 81, "speech": None},
            {"index": 1, "who": "pylyp", "start": 90, "end": 150, "speech": SPOKEN},
            {"index": 2, "who": None, "start": 150, "end": 150, "speech": None},
        ]
        data = {"format": 1, "fps": 30, "duration": 1800, "lines": lines}
        (out / "timeline-de.json").write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def root(tmp_path):
    (tmp_path / ".env").write_text(
        "YOUTUBE_ANALYTICS_CLIENT_ID=id\nYOUTUBE_ANALYTICS_CLIENT_SECRET=secret\n"
        "YOUTUBE_ANALYTICS_REFRESH_TOKEN=refresh-token-value\nYOUTUBE_API_KEY=key-value\n",
        encoding="utf-8",
    )
    _episode(
        tmp_path,
        "003-vechir-z-sirym",
        "Sieben Tabellen pro Saison, und keine passt zur anderen. Beim Wolf stimmt alles.",
    )
    _episode(
        tmp_path,
        "005-kobyli-lehshe",
        "Ausdrucken, unterschreiben, einscannen, mailen. Jede Woche dasselbe Formular.",
    )
    _episode(tmp_path, "002-medunko-v-splyachtsi", "Nur auf LinkedIn erschienen, nie als Short.")
    return tmp_path


def _api(root: Path, recorded: Recorded) -> YouTube:
    api = YouTube(root, client=httpx.Client(transport=httpx.MockTransport(recorded)))
    # values from the test .env only, never from this machine's environment
    api.env = dict(line.split("=", 1) for line in (root / ".env").read_text("utf-8").splitlines())
    return api


def _read(root: Path, video: str) -> dict:
    doc = json.loads((root / "stats" / f"{video}.json").read_text("utf-8"))
    jsonschema.validate(doc, SCHEMA, format_checker=jsonschema.FormatChecker())
    return doc


def test_recorded_answer_becomes_a_valid_file(root):
    result = export(_api(root, Recorded()), root, now=NOW)
    assert sorted(result.written) == ["AAAAAAAAAA3", "AAAAAAAAAA5"]
    doc = _read(root, "AAAAAAAAAA3")
    assert doc["project"] == "beekeeper"
    assert doc["episode_id"] == "003-vechir-z-sirym"
    assert doc["published_at"] == "2026-11-27T09:21:01Z"
    assert doc["period"] == {"start": "2026-11-27", "end": "2026-12-03"}
    assert doc["duration_s"] == 60.0
    assert doc["totals"] == {
        "views": 412,
        "engaged_views": 260,
        "average_view_percentage": 61.5,
        "average_view_duration_s": 28.0,
        "likes": 18,
        "comments": 2,
        "shares": 3,
        "subscribers_gained": 1,
    }
    assert doc["contract"] == "stats/v1.1"
    assert doc["traffic"] == {"SHORTS": 377, "SUBSCRIBER": 22, "YT_SEARCH": 13}
    ratios = [p["elapsedVideoTimeRatio"] for p in doc["retention"]["points"]]
    assert ratios == [0.01, 0.5, 1.0]
    assert doc["timeline"] == [
        {"kind": "line", "id": "l0", "start_s": 0.5, "end_s": 2.7},
        {"kind": "line", "id": "l1", "start_s": 3.0, "end_s": 5.0},
    ]


def test_his_own_videos_and_unpublished_episodes_stay_out(root):
    result = export(_api(root, Recorded()), root, now=NOW)
    assert "OWNVIDEO001" not in result.written
    assert not (root / "stats" / "OWNVIDEO001.json").exists()
    assert result.skipped == {
        "002-medunko-v-splyachtsi": "no single Short with its title on the channel"
    }


def test_video_without_enough_views_is_not_enough_data_not_zeros(root):
    export(_api(root, Recorded()), root, now=NOW)
    doc = _read(root, "AAAAAAAAAA5")
    assert doc["retention"] == {"status": "not_enough_data"}
    assert doc["totals"]["average_view_percentage"] is None
    assert doc["totals"]["average_view_duration_s"] is None
    # No counts and no traffic from YouTube: left out, never written as zeros.
    assert "likes" not in doc["totals"] and "traffic" not in doc


def test_no_line_text_and_no_token_in_files(root):
    export(_api(root, Recorded()), root, now=NOW)
    for path in (root / "stats").iterdir():
        text = path.read_text("utf-8")
        for secret in (SPOKEN, "fake-access", "refresh-token-value", "key-value", "secret"):
            assert secret not in text


def test_episode_without_timeline_is_skipped_and_named(root):
    (root / "out" / "005-kobyli-lehshe" / "timeline-de.json").unlink()
    result = export(_api(root, Recorded()), root, now=NOW)
    assert result.written == ["AAAAAAAAAA3"]
    assert result.skipped["005-kobyli-lehshe"] == "no timeline-de.json, length unknown"


def test_rerun_rewrites_the_same_files(root):
    export(_api(root, Recorded()), root, now=NOW)
    first = sorted(p.name for p in (root / "stats").iterdir())
    export(_api(root, Recorded()), root, now=NOW + dt.timedelta(days=1))
    assert sorted(p.name for p in (root / "stats").iterdir()) == first
    assert _read(root, "AAAAAAAAAA3")["period"]["end"] == "2026-12-04"


def test_api_failure_raises_without_body_or_token(root):
    with pytest.raises(StatsError) as error:
        export(_api(root, Recorded(fail_analytics=True)), root, now=NOW)
    assert "HTTP 403" in str(error.value)
    assert "secret" not in str(error.value)


def test_nothing_built_makes_no_calls(tmp_path):
    (tmp_path / "out").mkdir()
    recorded = Recorded()
    api = YouTube(tmp_path, client=httpx.Client(transport=httpx.MockTransport(recorded)))
    result = export(api, tmp_path, now=NOW)
    assert result.written == [] and recorded.requests == []


def test_match_needs_one_clear_title():
    uploads = [
        {"id": "a", "title": "Kurz", "published_at": "2026-12-01T07:00:00Z"},
        {"id": "b", "title": "Wenn ‹Daten› fehlen, hilft", "published_at": "x"},
    ]
    assert match("Kurz und knapp.", uploads) is None  # too short to tell
    assert match("Wenn <Daten> fehlen, hilft Python.", uploads) == uploads[1]
    assert match("Wenn <Daten> fehlen, hilft Python.", uploads + uploads[1:]) is None
    assert match("", uploads) is None


def test_a_video_once_found_stays_found_after_a_new_title(root):
    export(_api(root, Recorded()), root, now=NOW)
    # an edit (T41) gave the Short a title that no longer starts the post
    post = root / "out" / "003-vechir-z-sirym" / "post_de.txt"
    post.write_text("Ein ganz anderer Anfang des Posts, länger als zwölf.\n", encoding="utf-8")
    result = export(_api(root, Recorded()), root, now=NOW + dt.timedelta(days=1))
    assert sorted(result.written) == ["AAAAAAAAAA3", "AAAAAAAAAA5"]
    assert _read(root, "AAAAAAAAAA3")["episode_id"] == "003-vechir-z-sirym"
