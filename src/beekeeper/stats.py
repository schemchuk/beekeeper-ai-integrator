"""Daily `stats/v1.1` export of the factory's YouTube Shorts for the producer (T38, T39).

Postpilot publishes the German reel on Volodymyr's main channel "shemchuk", next to his own
videos. A Short is the factory's when its title is the start of the first line of the
episode's `post_de.txt` (postpilot takes the first line, or its first sentence when the line
is over 100 characters), so his own videos never get into the export.

One file per Short, `stats/<video_id>.json`, in the producer's contract `stats/v1.1`
(schemchuk/producer, ADR 011, its T20): ids, totals with likes, comments, shares and
subscribers gained, views by traffic source, the retention curve and the timeline of lines by
id. Never the text of a line or a title, never a token. Read-only: `yt-analytics.readonly`
(H3) and the public Data API with a key.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx

ANALYTICS_API = "https://youtubeanalytics.googleapis.com/v2"
DATA_API = "https://www.googleapis.com/youtube/v3"
TOKEN_API = "https://oauth2.googleapis.com/token"
CHANNEL_ID = "UCBitajaLEkWktRwP3-_3UfA"  # his main channel "shemchuk", where postpilot posts
PACIFIC = ZoneInfo("America/Los_Angeles")
CONTRACT = "stats/v1.1"
PROJECT = "beekeeper"
STATS_DIR = Path("stats")
PAGES = 4  # uploads read per run: 4 x 50 newest, 1 unit each
MIN_TITLE = 12  # a shorter title is too weak to call a video the factory's
TOTALS = (
    "views,engagedViews,averageViewPercentage,averageViewDuration,"
    "likes,comments,shares,subscribersGained"
)
# Counts of stats/v1.1 `totals`, by YouTube Analytics metric; left out when YouTube gives none.
COUNTS = {
    "likes": "likes",
    "comments": "comments",
    "shares": "shares",
    "subscribers_gained": "subscribersGained",
}
RETENTION = "audienceWatchRatio,relativeRetentionPerformance"

log = logging.getLogger(__name__)


class StatsError(RuntimeError):
    """Configuration or API error; tokens and response bodies are never in the message."""


def _env(root: Path) -> dict[str, str]:
    values = dict(os.environ)
    path = root / ".env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                name, value = line.split("=", 1)
                if not values.get(name.strip()):
                    values[name.strip()] = value.strip().strip("\"'")
    return values


@dataclass
class YouTube:
    """Read-only Analytics (OAuth refresh token) and public Data API (key) calls."""

    root: Path
    client: httpx.Client = field(default_factory=lambda: httpx.Client(timeout=30))
    env: dict[str, str] = field(init=False)
    token: str = field(init=False, default="")

    def __post_init__(self) -> None:
        self.env = _env(self.root)

    def _required(self, name: str) -> str:
        value = self.env.get(name, "")
        if not value:
            raise StatsError(f"{name} is not set in environment or .env")
        return value

    def _get(self, url: str, params: dict[str, str], what: str, **kw: Any) -> httpx.Response:
        try:
            response = self.client.get(url, params=params, **kw)
        except httpx.HTTPError as exc:
            raise StatsError(f"{what} failed ({type(exc).__name__})") from None
        if response.status_code != 200:
            raise StatsError(f"{what} failed (HTTP {response.status_code})")
        return response

    def _access_token(self) -> str:
        if not self.token:
            try:
                response = self.client.post(
                    TOKEN_API,
                    data={
                        "client_id": self._required("YOUTUBE_ANALYTICS_CLIENT_ID"),
                        "client_secret": self._required("YOUTUBE_ANALYTICS_CLIENT_SECRET"),
                        "refresh_token": self._required("YOUTUBE_ANALYTICS_REFRESH_TOKEN"),
                        "grant_type": "refresh_token",
                    },
                )
            except httpx.HTTPError as exc:
                raise StatsError(f"OAuth refresh failed ({type(exc).__name__})") from None
            if response.status_code != 200:
                raise StatsError(f"OAuth refresh failed (HTTP {response.status_code})")
            self.token = str(response.json().get("access_token", ""))
            if not self.token:
                raise StatsError("OAuth refresh returned no access token")
        return self.token

    def query(
        self, start: dt.date, end: dt.date, metrics: str, dimensions: str, video: str
    ) -> list[dict[str, Any]]:
        params = {
            "ids": "channel==MINE",
            "startDate": start.isoformat(),
            "endDate": end.isoformat(),
            "metrics": metrics,
            "dimensions": dimensions,
            "filters": f"video=={video}",
        }
        headers = {"Authorization": f"Bearer {self._access_token()}"}
        body = self._get(f"{ANALYTICS_API}/reports", params, "YouTube Analytics", headers=headers)
        data = body.json()
        names = [column["name"] for column in data.get("columnHeaders", [])]
        return [dict(zip(names, row, strict=False)) for row in data.get("rows", [])]

    def uploads(self) -> list[dict[str, str]]:
        """The newest uploads of the main channel: id, title, published_at."""
        key = self._required("YOUTUBE_API_KEY")
        playlist = "UU" + CHANNEL_ID[2:]  # the channel's uploads playlist
        found: list[dict[str, str]] = []
        page = ""
        for _ in range(PAGES):
            params = {"part": "snippet", "playlistId": playlist, "maxResults": "50", "key": key}
            if page:
                params["pageToken"] = page
            data = self._get(f"{DATA_API}/playlistItems", params, "YouTube uploads").json()
            for item in data.get("items", []):
                snippet = item.get("snippet", {})
                video = snippet.get("resourceId", {}).get("videoId")
                if video and snippet.get("publishedAt"):
                    title = str(snippet.get("title", ""))
                    found.append(
                        {"id": video, "title": title, "published_at": snippet["publishedAt"]}
                    )
            page = data.get("nextPageToken", "")
            if not page:
                break
        return found


@dataclass
class ExportResult:
    written: list[str] = field(default_factory=list)
    skipped: dict[str, str] = field(default_factory=dict)


def _first_line(out: Path) -> str:
    path = out / "post_de.txt"
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8").strip()
    return text.splitlines()[0].strip() if text else ""


def match(first_line: str, uploads: list[dict[str, str]]) -> dict[str, str] | None:
    """The one upload whose title starts the episode's post; none or several -> None."""
    if not first_line:
        return None
    hits = []
    for upload in uploads:
        title = upload["title"].translate(str.maketrans("‹›", "<>")).strip()
        if len(title) >= MIN_TITLE and first_line.startswith(title):
            hits.append(upload)
    return hits[0] if len(hits) == 1 else None


def known(target: Path) -> dict[str, str]:
    """Episode -> video id from the files written before: a video once found stays found,
    also after an edit gave it a new title (T41)."""
    found: dict[str, str] = {}
    for path in sorted(target.glob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(doc, dict) and doc.get("episode_id") and doc.get("video_id"):
            found[str(doc["episode_id"])] = str(doc["video_id"])
    return found


def timeline(out: Path) -> tuple[list[dict[str, Any]], float | None]:
    """Lines of the German reel by id (`l<index>`), and its exact length in seconds."""
    path = out / "timeline-de.json"
    if not path.is_file():
        return [], None
    data = json.loads(path.read_text(encoding="utf-8"))
    fps = float(data["fps"])
    lines = [
        {
            "kind": "line",
            "id": f"l{line['index']}",
            "start_s": round(line["start"] / fps, 3),
            "end_s": round(line["end"] / fps, 3),
        }
        for line in data.get("lines", [])
        if line["end"] > line["start"]
    ]
    return lines, round(data["duration"] / fps, 3)


def _utc(moment: dt.datetime) -> str:
    return moment.astimezone(dt.UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _number(row: dict[str, Any], key: str) -> float | None:
    value = row.get(key)
    return float(value) if value is not None else None


def build_stats(
    api: YouTube,
    episode: str,
    upload: dict[str, str],
    duration_s: float,
    lines: list[dict[str, Any]],
    now: dt.datetime,
) -> dict[str, Any]:
    """One `stats/v1.1` document. No rows from YouTube means not enough data, never zeros."""
    video = upload["id"]
    published = dt.datetime.fromisoformat(upload["published_at"].replace("Z", "+00:00"))
    start = published.astimezone(PACIFIC).date()
    end = max(now.astimezone(PACIFIC).date(), start)
    rows = api.query(start, end, TOTALS, "video", video)
    totals = rows[0] if rows else {}
    curve = api.query(start, end, RETENTION, "elapsedVideoTimeRatio", video)
    points = sorted(
        (
            {
                "elapsedVideoTimeRatio": float(row["elapsedVideoTimeRatio"]),
                "audienceWatchRatio": float(row["audienceWatchRatio"]),
                "relativeRetentionPerformance": float(row["relativeRetentionPerformance"]),
            }
            for row in curve
        ),
        key=lambda point: point["elapsedVideoTimeRatio"],
    )
    sources = api.query(start, end, "views", "insightTrafficSourceType", video)
    traffic = {
        str(row["insightTrafficSourceType"]): int(_number(row, "views") or 0) for row in sources
    }
    counts = {
        name: int(value)
        for name, metric in COUNTS.items()
        if (value := _number(totals, metric)) is not None
    }
    doc: dict[str, Any] = {
        "contract": CONTRACT,
        "made_at": _utc(now),
        "project": PROJECT,
        "video_id": video,
        "episode_id": episode,
        "plan_id": None,
        "published_at": _utc(published),
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "duration_s": duration_s,
        "totals": {
            "views": int(_number(totals, "views") or 0),
            "engaged_views": int(_number(totals, "engagedViews") or 0),
            "average_view_percentage": _number(totals, "averageViewPercentage"),
            "average_view_duration_s": _number(totals, "averageViewDuration"),
            **counts,
        },
        "retention": (
            {"status": "ok", "points": points} if points else {"status": "not_enough_data"}
        ),
        "timeline": lines,
    }
    if traffic:
        doc["traffic"] = traffic
    return doc


def export(
    api: YouTube, root: Path, out_root: Path = Path("out"), now: dt.datetime | None = None
) -> ExportResult:
    """Write `stats/<video_id>.json` for every built episode found on the main channel."""
    current = now or dt.datetime.now(dt.UTC)
    result = ExportResult()
    folders = sorted(p for p in (root / out_root).iterdir() if (p / "post_de.txt").is_file())
    if not folders:
        return result
    uploads = api.uploads()
    target = root / STATS_DIR
    target.mkdir(parents=True, exist_ok=True)
    seen = known(target)
    for folder in folders:
        by_id = [u for u in uploads if u["id"] == seen.get(folder.name)]
        upload = by_id[0] if by_id else match(_first_line(folder), uploads)
        if upload is None:
            result.skipped[folder.name] = "no single Short with its title on the channel"
            continue
        lines, duration = timeline(folder)
        if not duration:
            result.skipped[folder.name] = "no timeline-de.json, length unknown"
            continue
        doc = build_stats(api, folder.name, upload, duration, lines, current)
        path = target / f"{upload['id']}.json"
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temp.replace(path)
        result.written.append(upload["id"])
    for episode, reason in result.skipped.items():
        log.info("stats export skipped %s: %s", episode, reason)
    return result
