import pytest

from beekeeper.factory import script


@pytest.fixture(autouse=True)
def no_brain_here(monkeypatch, tmp_path_factory, request):
    """Tests never read the brain's data clone of this machine.

    The flavour rules (brain T17) are tested in `test_flavour.py`; the script and edit tests
    use older episodes without flavour marks, so the factory's default check is off for
    them unless a test is marked `real_flavour`.
    """
    monkeypatch.setenv("BRAIN_DATA", str(tmp_path_factory.mktemp("no-brain")))
    if "real_flavour" not in request.keywords:
        monkeypatch.setattr(script, "flavour_check", lambda root, require: lambda episode: [])


def pytest_configure(config):
    config.addinivalue_line("markers", "real_flavour: run the factory's real flavour check")


@pytest.fixture(autouse=True)
def default_rhythm():
    """A test that sets the release rhythm (T40) leaves the default behind."""
    from beekeeper.factory import calendar

    yield
    calendar.use(calendar.Rhythm())
