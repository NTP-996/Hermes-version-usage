"""GET /summary over HTTP, with a stand-in for Hermes: the panel's figures, and what is saved."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

import plugin_api
from plugin_http import load_alone, request
from version_usage.hermes_state import PLUGIN_NAME

NOW = 1797000000.0
REFLOG = (
    "aaa1111111\tHEAD@{1796200000}\tpull: Fast-forward\n"
    "ccc3333333\tHEAD@{1795800400}\tclone: from https://example.invalid/hermes-agent.git\n"
)
NAMES = {"aaa1111111": "v0.24.0", "ccc3333333": "v0.23.4", "ddd4444444": "v0.25.0"}


@dataclass(frozen=True)
class Row:
    """The fields of a Hermes session record that the plugin reads; many of them can be empty."""

    started_at: float | None
    model: str | None = "m"
    source: str | None = "tui"
    parent_session_id: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_read_tokens: int | None = None
    reasoning_tokens: int | None = None
    api_call_count: int | None = None
    estimated_cost_usd: float | None = None
    actual_cost_usd: float | None = None


@dataclass
class Hermes:
    """What the plugin asks Hermes and git for, and what they answer."""

    root: Path
    data: Path
    commit: str | None = "aaa1111111"
    derived_version: str | None = "0.24.0"
    git_works: bool = True
    git_error: Exception | None = None  # when git cannot start, or does not end in time
    rows: list[Row] = field(default_factory=list)
    git_asked: list[str] = field(default_factory=list)
    queries: list[dict[str, object]] = field(default_factory=list)
    reader_calls: list[str] = field(default_factory=list)

    @contextmanager
    def reader(self, profile_dir: Path) -> Generator[SimpleNamespace]:
        def list_sessions(query: SimpleNamespace, window: SimpleNamespace) -> list[SimpleNamespace]:
            self.reader_calls.append("list")
            self.queries.append({"profile": profile_dir, **vars(query), **vars(window)})
            return [SimpleNamespace(session=row) for row in self.rows]

        try:
            yield SimpleNamespace(
                ready=lambda: self.reader_calls.append("ready"),
                sessions=SimpleNamespace(list_sessions=list_sessions),
            )
        finally:
            self.reader_calls.append("close")

    def git(
        self, cmd: list[str], *, timeout: float, **_: object
    ) -> subprocess.CompletedProcess[str]:
        assert cmd[:3] == ["git", "-C", str(self.root)]
        self.git_asked.append(" ".join(cmd[3:4] + cmd[-1:]))
        if self.git_error is not None:
            raise self.git_error
        answers = {"reflog": REFLOG, "rev-parse": "aaa1111111\n", "describe": NAMES.get(cmd[-1])}
        answer = answers[cmd[3]] if self.git_works else None
        return subprocess.CompletedProcess(cmd, 0 if answer else 128, stdout=answer or "")


def stand_in(monkeypatch: pytest.MonkeyPatch, name: str, **members: object) -> None:
    module = ModuleType(name)
    vars(module).update(members)
    monkeypatch.setitem(sys.modules, name, module)


@pytest.fixture
def hermes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Hermes:
    fake = Hermes(root=tmp_path / "hermes-agent", data=tmp_path / "plugin-data")
    imported = tmp_path / "site-packages" / "hermes_cli"  # a link that leads to the checkout
    imported.parent.mkdir()
    imported.symlink_to(fake.root / "hermes_cli")
    stand_in(monkeypatch, "hermes_cli", __file__=str(imported / "__init__.py"))
    stand_in(
        monkeypatch,
        "hermes_cli.version_info",
        get_version_info=lambda: SimpleNamespace(
            commit=fake.commit, derived_version=fake.derived_version, base_version="0.24"
        ),
    )
    stand_in(monkeypatch, "plugins")
    stand_in(monkeypatch, "plugins.plugin_storage", plugin_data_dir=lambda name: fake.data / name)
    stand_in(monkeypatch, "persistence")
    stand_in(monkeypatch, "persistence.conversation")
    stand_in(
        monkeypatch,
        "persistence.conversation.sessions",
        SessionQuery=SimpleNamespace,
        SessionWindow=SimpleNamespace,
    )
    stand_in(
        monkeypatch,
        "persistence_assembly",
        open_persistence_reader=fake.reader,
        profile_scope=lambda: SimpleNamespace(profile_dir=tmp_path / "profile"),
    )
    monkeypatch.setattr(subprocess, "run", fake.git)
    monkeypatch.setattr(time, "time", lambda: NOW)
    return fake


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    return load_alone(plugin_api.__file__, monkeypatch)


SESSIONS = [
    Row(1795800000.0, input_tokens=70, output_tokens=30, api_call_count=1),
    Row(
        1795900000.0,
        input_tokens=900,
        output_tokens=100,
        cache_read_tokens=400,
        reasoning_tokens=50,
        api_call_count=4,
        estimated_cost_usd=0.5,
        actual_cost_usd=0.25,
    ),
    Row(1796300000.0, model="big", input_tokens=1500, output_tokens=500, api_call_count=4),
    Row(1796400000.0, source="cron", input_tokens=1000, output_tokens=0, api_call_count=2),
    Row(1796500000.0, model=None, source=None, parent_session_id="s4"),
]
TIMELINE = [
    {"label": "v0.23.4", "commit": "ccc3333333", "since": 1795800400.0},
    {"label": "v0.24.0", "commit": "aaa1111111", "since": 1796200000.0},
]


# What SESSIONS add up to for each version, newest first.
FIGURES = [
    {
        "version": "v0.24.0",
        "since": 1796200000.0,
        "sessions": 3,
        "api_calls": 6,
        "input_tokens": 2500,
        "output_tokens": 500,
        "cache_read_tokens": 0,
        "reasoning_tokens": 0,
        "estimated_cost_usd": 0.0,
        "actual_cost_usd": 0.0,
        "tokens_per_session": 1000.0,
        "tokens_per_call": 500.0,
        "cost_per_session": 0.0,
        "cache_read_per_session": 0.0,
        "change_pct": {
            "tokens_per_session": 0.0,
            "tokens_per_call": 100.0,
            "cost_per_session": -100.0,
        },
        "flags": {
            "tokens_per_session": "flat",
            "tokens_per_call": "up",
            "cost_per_session": "down",
        },
        "low_sample": True,
    },
    {
        "version": "v0.23.4",
        "since": 1795800400.0,
        "sessions": 1,
        "api_calls": 4,
        "input_tokens": 900,
        "output_tokens": 100,
        "cache_read_tokens": 400,
        "reasoning_tokens": 50,
        "estimated_cost_usd": 0.5,
        "actual_cost_usd": 0.25,
        "tokens_per_session": 1000.0,
        "tokens_per_call": 250.0,
        "cost_per_session": 0.5,
        "cache_read_per_session": 400.0,
        "change_pct": {
            "tokens_per_session": 900.0,
            "tokens_per_call": 150.0,
            "cost_per_session": None,
        },
        "flags": {
            "tokens_per_session": "up",
            "tokens_per_call": "up",
            "cost_per_session": None,
        },
        "low_sample": True,
    },
    {
        "version": "earlier install",
        "since": None,
        "sessions": 1,
        "api_calls": 1,
        "input_tokens": 70,
        "output_tokens": 30,
        "cache_read_tokens": 0,
        "reasoning_tokens": 0,
        "estimated_cost_usd": 0.0,
        "actual_cost_usd": 0.0,
        "tokens_per_session": 100.0,
        "tokens_per_call": 100.0,
        "cost_per_session": 0.0,
        "cache_read_per_session": 0.0,
        "change_pct": {
            "tokens_per_session": None,
            "tokens_per_call": None,
            "cost_per_session": None,
        },
        "flags": {
            "tokens_per_session": None,
            "tokens_per_call": None,
            "cost_per_session": None,
        },
        "low_sample": False,
    },
]


def test_the_summary_holds_the_figures_of_each_version_newest_first(
    hermes: Hermes, tmp_path: Path, api: ModuleType
) -> None:
    hermes.rows = SESSIONS

    status, body = request(api, "GET", "/summary")

    assert status == 200
    assert body == {
        "current_version": "v0.24.0",
        "versions": FIGURES,
        "models": ["m", "big"],
        "timeline": TIMELINE,
        "compared_metrics": ["tokens_per_session", "tokens_per_call", "cost_per_session"],
        "flag_threshold_pct": 10.0,
        "min_sessions_for_trend": 5,
        "earlier_install_label": "earlier install",
    }
    assert hermes.queries == [
        {
            "profile": tmp_path / "profile",
            "include_children": True,
            "project_compression_tips": False,
            "limit": sys.maxsize,
        }
    ]
    assert hermes.reader_calls == ["ready", "list", "close"]


@pytest.mark.parametrize(
    ("query", "sessions"),
    [
        ("", [3, 1, 1]),
        ("?source=interactive", [1, 1, 1]),
        ("?source=automated", [2]),
        ("?model=big", [1]),
        ("?model=m&source=all", [1, 1, 1]),
    ],
)
def test_the_summary_counts_only_the_sessions_asked_for(
    hermes: Hermes, api: ModuleType, query: str, sessions: list[int]
) -> None:
    hermes.rows = SESSIONS

    status, body = request(api, "GET", f"/summary{query}")

    assert status == 200
    assert isinstance(body, dict)
    assert [row["sessions"] for row in body["versions"]] == sessions
    assert body["models"] == ["m", "big"]


def test_a_session_without_a_start_time_belongs_to_the_earlier_install(
    hermes: Hermes, api: ModuleType
) -> None:
    hermes.rows = [Row(None)]

    _, body = request(api, "GET", "/summary")

    assert isinstance(body, dict)
    figures = [(row["version"], row["sessions"]) for row in body["versions"]]
    assert figures == [("v0.24.0", 0), ("earlier install", 1)]


def test_an_unknown_source_is_refused_before_hermes_is_asked(
    hermes: Hermes, api: ModuleType
) -> None:
    answer = request(api, "GET", "/summary?source=robots")

    detail = "source must be one of ['all', 'automated', 'interactive']"
    assert answer == (400, {"detail": detail})
    assert (hermes.git_asked, hermes.queries) == ([], [])


def test_the_manifest_names_the_parts_of_the_plugin_and_hides_its_tab() -> None:
    routes = Path(plugin_api.__file__)

    manifest = json.loads(routes.with_name("manifest.json").read_text(encoding="utf-8"))

    assert (manifest["name"], manifest["api"]) == (PLUGIN_NAME, routes.name)
    assert manifest["slots"] == ["analytics:top"]  # the slot of the page: src/index.test.tsx
    assert manifest["tab"]["hidden"] is True  # the panel is on the Analytics page, not in the menu


def test_the_timeline_is_saved_when_it_changed_and_only_then(
    hermes: Hermes, api: ModuleType
) -> None:
    saved = hermes.data / PLUGIN_NAME / "timeline.json"

    request(api, "GET", "/summary")
    first = saved.stat().st_ino
    request(api, "GET", "/summary")

    assert json.loads(saved.read_text(encoding="utf-8")) == TIMELINE
    assert saved.stat().st_ino == first  # a save replaces the file


def test_the_timeline_goes_to_the_data_folder_of_each_requests_profile(
    hermes: Hermes, api: ModuleType, tmp_path: Path
) -> None:
    request(api, "GET", "/summary")
    hermes.data = tmp_path / "another-profile"

    request(api, "GET", "/summary")

    assert (hermes.data / PLUGIN_NAME / "timeline.json").exists()


def test_when_the_sessions_cannot_be_read_the_request_fails_and_the_timeline_is_saved(
    hermes: Hermes, api: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(profile_dir: Path) -> None:
        raise PermissionError("no access to the sessions")

    monkeypatch.setattr(sys.modules["persistence_assembly"], "open_persistence_reader", refuse)

    with pytest.raises(PermissionError, match="no access to the sessions"):
        request(api, "GET", "/summary")

    assert (hermes.data / PLUGIN_NAME / "timeline.json").exists()


def test_a_version_seen_for_the_first_time_starts_now(hermes: Hermes, api: ModuleType) -> None:
    hermes.commit = "ddd4444444"

    _, body = request(api, "GET", "/summary")

    assert isinstance(body, dict)
    assert body["current_version"] == "v0.25.0"
    assert [(row["version"], row["sessions"]) for row in body["versions"]] == [("v0.25.0", 0)]
    assert body["timeline"] == [
        *TIMELINE,
        {"label": "v0.25.0", "commit": "ddd4444444", "since": NOW},
    ]


def test_git_names_each_commit_once_for_all_requests(hermes: Hermes, api: ModuleType) -> None:
    request(api, "GET", "/summary")
    request(api, "GET", "/summary")

    assert sorted(hermes.git_asked) == [
        "describe aaa1111111",
        "describe ccc3333333",
        "reflog HEAD",
        "reflog HEAD",
    ]


def test_the_checked_out_commit_names_the_version_when_hermes_states_none(
    hermes: Hermes, api: ModuleType
) -> None:
    hermes.commit = None

    _, body = request(api, "GET", "/summary")

    assert isinstance(body, dict)
    assert body["current_version"] == "v0.24.0"


def test_a_hermes_that_states_no_name_is_named_by_git(
    hermes: Hermes, api: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    states = SimpleNamespace(commit=hermes.commit)  # no derived_version, no base_version
    monkeypatch.setattr(sys.modules["hermes_cli.version_info"], "get_version_info", lambda: states)

    status, body = request(api, "GET", "/summary")

    assert status == 200
    assert isinstance(body, dict)
    assert body["current_version"] == "v0.24.0"


@pytest.mark.parametrize(
    "error",
    [None, FileNotFoundError("git"), subprocess.TimeoutExpired("git", 10)],
    ids=["no checkout", "no git", "a slow git"],
)
@pytest.mark.parametrize(("derived", "shown"), [("0.24.0", "0.24.0"), (None, "0.24")])
def test_without_git_the_panel_uses_the_version_that_hermes_states(
    hermes: Hermes, api: ModuleType, error: Exception | None, derived: str | None, shown: str
) -> None:
    hermes.git_works, hermes.git_error = False, error
    hermes.commit, hermes.derived_version = None, derived

    status, body = request(api, "GET", "/summary")

    assert status == 200
    assert isinstance(body, dict)
    assert body["current_version"] == shown
    assert body["timeline"] == [{"label": shown, "commit": "", "since": NOW}]
