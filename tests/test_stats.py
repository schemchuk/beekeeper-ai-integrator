"""stats/v1.2 export for the producer (T38, T39, T56, T60) from recorded answers, no network."""

import datetime as dt
import json
from pathlib import Path

import httpx
import jsonschema
import pytest

from beekeeper.stats import CHANNEL_ID, UA_CHANNEL_ID, StatsError, YouTube, export, match

FIXTURES = Path(__file__).parent / "fixtures/stats"
ANSWERS = json.loads((FIXTURES / "answers.json").read_text("utf-8"))
# Copy of the producer's contract (schemchuk/producer schema/stats.v1.2.json at 5008e2f,
# see README there).
SCHEMA = json.loads((FIXTURES / "stats.v1.2.json").read_text("utf-8"))
PLAN = "plan-005-de-hivewood-20261220T060000Z"
NOW = dt.datetime(2026, 12, 4, 6, 30, tzinfo=dt.UTC)
SPOKEN = "Jede Woche dasselbe Formular"
UA_PLAN = "plan-008-ua-lively-comedy-20261214T061358Z"
UA_FIRST = "Місячний звіт упав, бо хтось перейменував колонку в Excel. Знайомо?"
CHANNEL_OF = {"AAAAAAAAAA3": CHANNEL_ID, "AAAAAAAAAA5": CHANNEL_ID, "UAUAUAUAUA5": UA_CHANNEL_ID}


class Recorded:
    def __init__(self, fail_analytics: int = 0, public: bool = True):
        self.requests: list[httpx.Request] = []
        self.fail_analytics = fail_analytics
        self.public = public

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        params = request.url.params
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json=ANSWERS["token"])
        if request.url.path.endswith("/playlistItems"):
            playlists = {
                "UUBitajaLEkWktRwP3-_3UfA": "uploads",
                "UUN2eJhawT5VpakXUYizN_Kg": "uploads_ua",
            }
            return httpx.Response(200, json=ANSWERS[playlists[params["playlistId"]]])
        if request.url.path.endswith("/videos"):
            assert params["part"] == "statistics"
            answer = ANSWERS["videos"][params["id"]] if self.public else {"items": []}
            return httpx.Response(200, json=answer)
        if request.url.path.endswith("/reports"):
            video = params["filters"].removeprefix("video==")
            # each Short's own channel by id, never channel==MINE (T56, T60)
            assert params["ids"] == f"channel=={CHANNEL_OF[video]}"
            if self.fail_analytics:
                return httpx.Response(self.fail_analytics, json={"error": "secret detail"})
            kind = {"video": "totals", "insightTrafficSourceType": "traffic"}.get(
                params["dimensions"], "curve"
            )
            return httpx.Response(200, json=ANSWERS[kind][video])
        return httpx.Response(404)


def _episode(
    root: Path, name: str, first_line: str, timeline: bool = True, lang: str = "de"
) -> None:
    out = root / "out" / name
    out.mkdir(parents=True, exist_ok=True)
    (out / f"post_{lang}.txt").write_text(f"{first_line}\n\nMehr Text.\n", encoding="utf-8")
    if timeline:
        lines = [
            {"index": 0, "who": None, "start": 15, "end": 81, "speech": None},
            {"index": 1, "who": "pylyp", "start": 90, "end": 150, "speech": SPOKEN},
            {"index": 2, "who": None, "start": 150, "end": 150, "speech": None},
        ]
        data = {"format": 1, "fps": 30, "duration": 1800, "lines": lines}
        (out / f"timeline-{lang}.json").write_text(json.dumps(data), encoding="utf-8")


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
        "source": "analytics",
    }
    assert doc["contract"] == "stats/v1.2"
    assert doc["plan_id"] is None  # a classic reel has no director's plan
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


def test_short_without_analytics_row_gets_public_counters_never_zeros(root):
    export(_api(root, Recorded()), root, now=NOW)
    doc = _read(root, "AAAAAAAAAA5")
    # comments are hidden on it: left out, never 0; Analytics-only numbers null or absent
    assert doc["totals"] == {
        "views": 57,
        "engaged_views": None,
        "average_view_percentage": None,
        "average_view_duration_s": None,
        "likes": 4,
        "source": "public",
    }
    assert doc["retention"] == {"status": "not_enough_data"}
    assert "traffic" not in doc


def test_short_with_no_numbers_anywhere_is_skipped(root):
    result = export(_api(root, Recorded(public=False)), root, now=NOW)
    assert result.written == ["AAAAAAAAAA3"]
    assert result.skipped["005-kobyli-lehshe"] == "YouTube has no numbers for it yet"


def test_drawn_reel_carries_its_plan_id(root):
    out = root / "out" / "005-kobyli-lehshe"
    (out / "reel_de.mp4.render.json").write_text(
        json.dumps({"contract": "render/v1.2", "plan": {"id": PLAN, "hash": "0" * 64}}),
        encoding="utf-8",
    )
    export(_api(root, Recorded()), root, now=NOW)
    assert _read(root, "AAAAAAAAAA5")["plan_id"] == PLAN
    assert _read(root, "AAAAAAAAAA3")["plan_id"] is None


def test_broken_render_record_is_no_plan(root):
    (root / "out" / "005-kobyli-lehshe" / "reel_de.mp4.render.json").write_text(
        "{", encoding="utf-8"
    )
    export(_api(root, Recorded()), root, now=NOW)
    assert _read(root, "AAAAAAAAAA5")["plan_id"] is None


def test_trial_plan_without_record_is_no_plan(root):
    # a director's trial plan in a classic reel's folder does not make the reel drawn
    (root / "out" / "005-kobyli-lehshe" / "plan-de.json").write_text(
        json.dumps({"contract": "shotplan/v1.3", "id": PLAN}), encoding="utf-8"
    )
    export(_api(root, Recorded()), root, now=NOW)
    assert _read(root, "AAAAAAAAAA5")["plan_id"] is None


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


@pytest.mark.parametrize("status", [401, 403])
def test_refused_query_stops_the_export_without_body_or_token(root, status):
    with pytest.raises(StatsError) as error:
        export(_api(root, Recorded(fail_analytics=status)), root, now=NOW)
    assert f"refused (HTTP {status})" in str(error.value)
    assert CHANNEL_ID in str(error.value)
    assert "secret" not in str(error.value)
    assert not list((root / "stats").glob("*.json"))


def test_other_api_failure_raises(root):
    with pytest.raises(StatsError, match="HTTP 500"):
        export(_api(root, Recorded(fail_analytics=500)), root, now=NOW)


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


def _ua_episode(root: Path, timeline: bool = True) -> Path:
    """005 built in UA too: a drawn Ukrainian reel, two seconds longer than the German."""
    _episode(root, "005-kobyli-lehshe", UA_FIRST, timeline=False, lang="ua")
    out = root / "out" / "005-kobyli-lehshe"
    if timeline:
        lines = [{"index": 0, "who": "pylyp", "start": 30, "end": 120, "speech": "Знайомо?"}]
        data = {"format": 1, "fps": 30, "duration": 1860, "lines": lines}
        (out / "timeline-ua.json").write_text(json.dumps(data), encoding="utf-8")
    (out / "reel_ua.mp4.render.json").write_text(
        json.dumps({"contract": "render/v1.2", "plan": {"id": UA_PLAN, "hash": "0" * 64}}),
        encoding="utf-8",
    )
    return out


def test_ukrainian_reel_gets_its_own_file_with_its_own_plan_and_timeline(root):
    _ua_episode(root)
    result = export(_api(root, Recorded()), root, now=NOW)
    assert sorted(result.written) == ["AAAAAAAAAA3", "AAAAAAAAAA5", "UAUAUAUAUA5"]
    de, ua = _read(root, "AAAAAAAAAA5"), _read(root, "UAUAUAUAUA5")
    assert de["episode_id"] == ua["episode_id"] == "005-kobyli-lehshe"
    assert de["plan_id"] is None and ua["plan_id"] == UA_PLAN
    assert ua["duration_s"] == 62.0
    assert ua["timeline"] == [{"kind": "line", "id": "l0", "start_s": 1.0, "end_s": 4.0}]
    assert ua["published_at"] == "2026-12-03T08:05:00Z"
    assert ua["totals"] == {
        "views": 23,
        "engaged_views": None,
        "average_view_percentage": None,
        "average_view_duration_s": None,
        "likes": 2,
        "comments": 1,
        "source": "public",
    }
    assert "Знайомо" not in (root / "stats" / "UAUAUAUAUA5.json").read_text("utf-8")


def test_hivewood_shorts_on_plitkivtsi_are_never_written(root):
    _ua_episode(root)
    result = export(_api(root, Recorded()), root, now=NOW)
    assert "HIVEWOOD001" not in result.written
    assert not (root / "stats" / "HIVEWOOD001.json").exists()


def test_ukrainian_reel_not_on_plitkivtsi_is_skipped_by_language(root):
    _episode(root, "003-vechir-z-sirym", "Ще не вийшов на Плітківцях, тільки німецький.", lang="ua")
    result = export(_api(root, Recorded()), root, now=NOW)
    assert sorted(result.written) == ["AAAAAAAAAA3", "AAAAAAAAAA5"]
    assert result.skipped["003-vechir-z-sirym (ua)"] == (
        "no single Short with its title on the channel"
    )


def test_ukrainian_reel_without_timeline_is_skipped_and_named(root):
    _ua_episode(root, timeline=False)
    result = export(_api(root, Recorded()), root, now=NOW)
    assert "UAUAUAUAUA5" not in result.written
    assert result.skipped["005-kobyli-lehshe (ua)"] == "no timeline-ua.json, length unknown"


def test_both_videos_of_one_episode_stay_found_after_new_titles(root):
    out = _ua_episode(root)
    export(_api(root, Recorded()), root, now=NOW)
    (out / "post_de.txt").write_text("Ein ganz anderer Anfang, länger als zwölf.\n", "utf-8")
    (out / "post_ua.txt").write_text("Зовсім інший початок допису, довший.\n", "utf-8")
    result = export(_api(root, Recorded()), root, now=NOW + dt.timedelta(days=1))
    assert sorted(result.written) == ["AAAAAAAAAA3", "AAAAAAAAAA5", "UAUAUAUAUA5"]
    assert _read(root, "UAUAUAUAUA5")["plan_id"] == UA_PLAN
    assert _read(root, "AAAAAAAAAA5")["plan_id"] is None


def test_refused_ukrainian_query_names_plitkivtsi(root):
    _ua_episode(root)

    class RefuseUa(Recorded):
        def __call__(self, request):
            filters = request.url.params.get("filters", "")
            if request.url.path.endswith("/reports") and filters == "video==UAUAUAUAUA5":
                return httpx.Response(403, json={"error": "secret detail"})
            return super().__call__(request)

    with pytest.raises(StatsError) as error:
        export(_api(root, RefuseUa()), root, now=NOW)
    assert UA_CHANNEL_ID in str(error.value) and "secret" not in str(error.value)
