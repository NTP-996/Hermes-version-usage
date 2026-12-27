"""The plugin's API file itself, loaded as Hermes loads it; its services have tests of their own."""

import inspect
import sys
from pathlib import Path
from types import ModuleType

import pytest

import plugin_api
from plugin_http import load_alone


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    return load_alone(plugin_api.__file__, monkeypatch)


def test_no_route_runs_on_the_event_loop_of_hermes(api: ModuleType) -> None:
    """FastAPI gives a plain function a thread; an async one stops Hermes while git answers."""
    is_async = {r.path: inspect.iscoroutinefunction(r.endpoint) for r in api.router.routes}

    assert is_async == {"/summary": False, "/lab": False, "/lab/run": False}


def test_its_modules_get_a_private_name_and_no_place_on_the_path(api: ModuleType) -> None:
    folder = Path(plugin_api.__file__).resolve().parent

    assert "hermes_version_usage_core.summary_service" in sys.modules
    assert "version_usage" not in sys.modules
    assert folder not in [Path(p).resolve() for p in sys.path]
