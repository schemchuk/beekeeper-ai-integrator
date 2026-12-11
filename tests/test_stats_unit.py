from configparser import ConfigParser
from pathlib import Path

DEPLOY = Path(__file__).parent.parent / "deploy"


def _unit(name: str) -> ConfigParser:
    unit = ConfigParser(strict=False, interpolation=None)
    unit.optionxform = str  # keep the CamelCase keys
    unit.read_string((DEPLOY / name).read_text())
    return unit


def test_stats_run_is_retried_every_hour_up_to_seven_starts():
    unit = _unit("beekeeper-stats.service")
    assert unit["Service"]["Type"] == "oneshot"
    assert unit["Service"]["Restart"] == "on-failure"
    assert unit["Service"]["RestartSec"] == "1h"
    assert unit["Unit"]["StartLimitBurst"] == "7"
    assert unit["Unit"]["StartLimitIntervalSec"] == "23h"


def test_the_limit_window_ends_before_tomorrows_timer_start():
    # 7 starts an hour apart fit in 6 hours; the window must be shorter than a day, or the
    # next day's timer start could count the first start of today and be refused.
    window = int(_unit("beekeeper-stats.service")["Unit"]["StartLimitIntervalSec"].rstrip("h"))
    assert 6 < window < 24


def test_the_run_waits_for_dns_before_it_starts():
    # `After=network-online.target` does nothing in a user unit, so the unit waits itself.
    service = _unit("beekeeper-stats.service")["Service"]
    assert "getent hosts www.googleapis.com" in service["ExecStartPre"]
    assert "timeout 600" in service["ExecStartPre"]
