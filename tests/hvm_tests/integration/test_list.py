"""``hvm list``: the live install, what runs in this folder (``-c``), the default (``-d``), and
with ``--available`` the versions a git remote offers, cached for an hour; human, plain and JSON.

The remotes are local git repositories, so listing them needs no network.
"""

from __future__ import annotations

import json
import shutil
import stat
import time
from pathlib import Path

import pytest

from hvm.core.index import IndexCache, TagRef, render_cache
from hvm_tests.integration.test_drift_cli import (
    Hvm,
    LiveHermes,
    executable,
    git,
    go_to,
    hvm_home,
)

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

RELEASES = ("v0.23.3", "v0.23.4", "v0.23.5", "v0.23.6", "v0.24.0-rc1")
SHA = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture
def live(isolated_home: Path) -> LiveHermes:
    return LiveHermes.install(isolated_home)


@pytest.fixture
def hvm(capsys: pytest.CaptureFixture[str]) -> Hvm:
    return Hvm(capsys)


@pytest.fixture
def project(isolated_home: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = isolated_home / "project"
    folder.mkdir()
    go_to(monkeypatch, folder)
    return folder


def repository(path: Path, *tags: str) -> Path:
    """A git repository with one commit per tag."""
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", "main")
    for tag in tags:
        git(path, "commit", "-q", "--allow-empty", "-m", tag)
        git(path, "tag", tag)
    return path


@pytest.fixture
def origin(live: LiveHermes, tmp_path: Path) -> Path:
    """The live checkout's origin, offering `RELEASES`."""
    remote = repository(tmp_path / "origin", *RELEASES)
    git(live.checkout, "remote", "add", "origin", str(remote))
    return remote


def write_cache(home: Path, remote: Path | str, age: float, *names: str) -> None:
    cache = IndexCache(
        remote=str(remote),
        fetched_at=time.time() - age,
        tags=tuple(TagRef(name, SHA) for name in names),
    )
    path = hvm_home(home) / "cache/index.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_cache(cache))


def write_hooks(home: Path, hooks: object) -> Path:
    path = hvm_home(home) / "hooks.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(hooks))
    return path


# --- the live install ----------------------------------------------------------------------------


def test_list_shows_the_live_install_with_its_commit(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    done = hvm("list")

    assert (done.code, done.err) == (0, "")
    assert done.out == f"v0.23.4  default, live  commit {live.head[:12]}\n"


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(("list", "--format", "plain"), id="list"),
        pytest.param(("list", "all", "--format", "plain"), id="all"),
        pytest.param(("list", "hermes", "--format", "plain"), id="hermes"),
        pytest.param(("list", "--default", "--format", "plain"), id="default"),
    ],
)
def test_list_plain_names_the_live_install_as_the_default(
    live: LiveHermes, hvm: Hvm, project: Path, argv: tuple[str, ...]
) -> None:
    done = hvm(*argv)

    assert (done.code, done.out, done.err) == (0, "runtime hermes@v0.23.4 (default, live)\n", "")


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(("--json", "list"), id="json-option"),
        pytest.param(("list", "--format", "json"), id="json-format"),
        pytest.param(("list", "--json", "--format", "json"), id="both"),
    ],
)
def test_list_json_describes_each_version(
    live: LiveHermes, hvm: Hvm, project: Path, argv: tuple[str, ...]
) -> None:
    done = hvm(*argv)

    assert done.code == 0
    assert json.loads(done.out) == [
        {
            "tool": "hermes",
            "version": "v0.23.4",
            "labels": ["default", "live"],
            "commit": live.head,
            "source": None,
        }
    ]


def test_list_shows_a_live_install_without_a_known_release_as_unknown(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    head = live.commit()

    done = hvm("list")

    assert done.out == f"unknown  default, live  commit {head[:12]}\n"


# --- what runs here ------------------------------------------------------------------------------


def test_list_current_says_which_pin_chose_the_version(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    pin = project / ".hermes-version"
    pin.write_text("0.23.4\n")

    plain, human = hvm("list", "-c", "--format", "plain"), hvm("list", "--current")

    assert plain.out == f"runtime hermes@v0.23.4 (current @ {pin}, default, live)\n"
    assert human.out == f"v0.23.4  current, default, live  pinned by {pin}\n"


def test_list_current_without_a_pin_is_the_default(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    done = hvm("list", "-c", "--format", "plain")

    assert done.out == "runtime hermes@v0.23.4 (current, default, live)\n"


def test_list_current_shows_a_pinned_version_that_is_missing(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    pin = project / ".hermes-version"
    pin.write_text("v0.23.5\n")

    done = hvm("list", "-c", "--format", "plain")

    assert (done.code, done.out) == (0, f"runtime hermes@v0.23.5 (current @ {pin}, missing)\n")


def test_list_current_shows_what_the_environment_chose(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HVM_HERMES_VERSION", "hermes@0.23.4")

    done = hvm("list", "-c", "--format", "plain")

    assert done.out == "runtime hermes@v0.23.4 (current @ HVM_HERMES_VERSION, default, live)\n"


def test_list_current_reports_a_broken_pin_as_a_usage_error(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    pin = project / ".hermes-version"
    pin.write_text("extends\n")

    done = hvm("list", "-c")

    assert (done.code, done.out, done.err) == (2, "", f"hvm: invalid version in {pin}\n")


# --- conflicting options -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        pytest.param(
            ("list", "-c", "-d"), "--current and --default cannot be used together", id="c-d"
        ),
        pytest.param(
            ("--json", "list", "--format", "plain"),
            "--json and --format plain cannot be used together",
            id="json-plain",
        ),
        pytest.param(
            ("list", "--format", "human", "--json"),
            "--json and --format human cannot be used together",
            id="json-human",
        ),
    ],
)
def test_conflicting_list_options_are_a_usage_error(
    live: LiveHermes, hvm: Hvm, project: Path, argv: tuple[str, ...], message: str
) -> None:
    done = hvm(*argv)

    assert (done.code, done.out, done.err) == (2, "", f"hvm: {message}\n")


# --- available versions --------------------------------------------------------------------------


def test_list_available_adds_the_releases_of_the_origin_newest_first(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path
) -> None:
    done = hvm("list", "--available", "--format", "plain")

    assert (done.code, done.err) == (0, "")
    assert done.out == (
        "runtime hermes@v0.23.4 (default, live, available)\n"
        "runtime hermes@v0.23.6 (available, latest)\n"
        "runtime hermes@v0.23.5 (available)\n"
        "runtime hermes@v0.23.3 (available)\n"
    )


def test_list_available_in_human_and_json(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path
) -> None:
    human = hvm("list", "--available")
    as_json = hvm("--json", "list", "--available")

    assert human.out == (
        f"v0.23.4  default, live, available  commit {live.head[:12]}\n"
        "v0.23.6  available, latest\n"
        "v0.23.5  available\n"
        "v0.23.3  available\n"
    )
    assert [(row["version"], row["labels"]) for row in json.loads(as_json.out)] == [
        ("v0.23.4", ["default", "live", "available"]),
        ("v0.23.6", ["available", "latest"]),
        ("v0.23.5", ["available"]),
        ("v0.23.3", ["available"]),
    ]


def test_a_fresh_cache_is_used_without_asking_the_remote(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path
) -> None:
    first = hvm("list", "--available", "--format", "plain")
    shutil.rmtree(origin)  # the remote is gone: only the cache can answer now

    second = hvm("list", "--available", "--format", "plain")

    assert (second.code, second.out, second.err) == (0, first.out, "")


def test_refresh_fetches_the_index_again_and_implies_available(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path
) -> None:
    hvm("list", "--available")
    git(origin, "tag", "v0.23.7")

    cached = hvm("list", "--available", "--format", "plain")
    refreshed = hvm("list", "--refresh", "--format", "plain")

    assert "v0.23.7" not in cached.out
    assert "runtime hermes@v0.23.7 (available, latest)\n" in refreshed.out


def test_a_stale_cache_is_fetched_again(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path, isolated_home: Path
) -> None:
    write_cache(isolated_home, origin, 2 * 3600, "v0.23.3")

    done = hvm("list", "--available", "--format", "plain")

    assert "runtime hermes@v0.23.6 (available, latest)\n" in done.out


def test_a_cache_of_another_remote_is_not_used(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path, isolated_home: Path
) -> None:
    write_cache(isolated_home, "/srv/another/remote.git", 0, "v9.9.9")

    done = hvm("list", "--available", "--format", "plain")

    assert "v9.9.9" not in done.out
    assert "runtime hermes@v0.23.6 (available, latest)\n" in done.out


def test_a_failed_fetch_exits_7_and_shows_the_age_of_the_cache(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path, isolated_home: Path
) -> None:
    write_cache(isolated_home, origin, 2 * 3600 + 60, "v0.23.3")
    shutil.rmtree(origin)

    done = hvm("list", "--available")

    assert (done.code, done.out) == (7, "")
    assert done.err.startswith(f"hvm: cannot list the tags of {origin}: ")
    assert done.err.endswith(" (the cached version index is 2 hours old)\n")


def test_a_failed_refresh_exits_7_even_with_a_fresh_cache(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path
) -> None:
    hvm("list", "--available")
    shutil.rmtree(origin)

    done = hvm("list", "--refresh")

    assert (done.code, done.out) == (7, "")
    assert done.err.endswith(" (the cached version index is less than a minute old)\n")


def test_a_failed_fetch_without_a_cache_exits_7(
    live: LiveHermes, hvm: Hvm, project: Path, tmp_path: Path
) -> None:
    gone = tmp_path / "gone"
    git(live.checkout, "remote", "add", "origin", str(gone))

    done = hvm("list", "--available")

    assert (done.code, done.out) == (7, "")
    assert done.err.startswith(f"hvm: cannot list the tags of {gone}: ")
    assert "cached" not in done.err


def test_list_available_needs_a_remote(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    done = hvm("list", "--available")

    assert (done.code, done.out) == (1, "")
    assert done.err == (
        f"hvm: cannot list Hermes versions: the live checkout {live.checkout} has no origin"
        f" remote; set hermes.remote in {hvm_home(isolated_home) / 'hooks.json'}\n"
    )


# --- a remote whose URL holds credentials --------------------------------------------------------

CREDENTIALED = "https://someone:s3cret@example.invalid/hermes-agent.git"
HIDDEN = "https://***@example.invalid/hermes-agent.git"  # CREDENTIALED as hvm shows and keeps it


@pytest.fixture
def credentialed_origin(live: LiveHermes, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The live checkout's origin as a URL with a user and a password. git lists a local
    repository offering `RELEASES` in its place, and may use no network protocol at all.
    """
    remote = repository(tmp_path / "origin", *RELEASES)
    config = tmp_path / "gitconfig"
    config.write_text(f'[url "{remote}"]\n\tinsteadOf = {CREDENTIALED}\n')
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    git(live.checkout, "remote", "add", "origin", CREDENTIALED)
    return remote


def cached_remote_and_mode(home: Path) -> tuple[object, int]:
    """The remote the cache file holds, and the file's permission bits."""
    path = hvm_home(home) / "cache/index.json"
    return json.loads(path.read_text())["remote"], stat.S_IMODE(path.stat().st_mode)


def test_the_cache_keeps_the_remote_without_its_credentials_for_its_owner_only(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path, credentialed_origin: Path
) -> None:
    listed = hvm("list", "--available", "--format", "plain")
    shutil.rmtree(credentialed_origin)  # only the cache can answer now

    cached = hvm("list", "--available", "--format", "plain")

    assert (listed.code, listed.err) == (0, "")
    assert "runtime hermes@v0.23.6 (available, latest)\n" in listed.out
    assert (cached.code, cached.out, cached.err) == (0, listed.out, "")
    assert cached_remote_and_mode(isolated_home) == (HIDDEN, 0o600)
    assert "s3cret" not in (hvm_home(isolated_home) / "cache/index.json").read_text()


def test_a_cache_that_holds_the_credentials_is_used_and_loses_them_on_refresh(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path, credentialed_origin: Path
) -> None:
    write_cache(isolated_home, CREDENTIALED, 0, "v9.9.9")
    path = hvm_home(isolated_home) / "cache/index.json"
    # As an older hvm wrote it: with the remote as configured.
    path.write_text(json.dumps({**json.loads(path.read_text()), "remote": CREDENTIALED}))

    cached = hvm("list", "--available", "--format", "plain")
    refreshed = hvm("list", "--refresh", "--format", "plain")

    assert "runtime hermes@v9.9.9 (available, latest)\n" in cached.out
    assert "runtime hermes@v0.23.6 (available, latest)\n" in refreshed.out
    assert cached_remote_and_mode(isolated_home) == (HIDDEN, 0o600)


# --- hooks ---------------------------------------------------------------------------------------


def test_hooks_choose_the_remote_and_which_tags_are_versions(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path, isolated_home: Path, tmp_path: Path
) -> None:
    fork = repository(tmp_path / "fork", "v0.23.4", "v0.24.0-rc1", "v0.24.0-rc2", "nightly")
    write_hooks(
        isolated_home,
        {"hermes": {"remote": str(fork), "index": {"tag_pattern": r"v[0-9.]+(-rc[0-9]+)?"}}},
    )

    done = hvm("list", "--available", "--format", "plain")

    assert done.out == (
        "runtime hermes@v0.23.4 (default, live, available, latest)\n"
        "runtime hermes@v0.24.0-rc2 (available)\n"
        "runtime hermes@v0.24.0-rc1 (available)\n"
    )


def test_a_latest_hook_program_names_the_latest_version(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path, isolated_home: Path
) -> None:
    program = executable(isolated_home / "bin/latest-hermes", "#!/bin/sh\necho v0.23.5\n")
    write_hooks(
        isolated_home, {"hermes": {"latest": {"strategy": "bin", "command": [str(program)]}}}
    )

    done = hvm("list", "--available", "--format", "plain")

    assert "runtime hermes@v0.23.5 (available, latest)\n" in done.out
    assert "runtime hermes@v0.23.6 (available)\n" in done.out


def test_a_failing_latest_hook_program_is_an_error(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path, isolated_home: Path
) -> None:
    program = executable(isolated_home / "bin/latest-hermes", "#!/bin/sh\necho no >&2\nexit 3\n")
    write_hooks(
        isolated_home, {"hermes": {"latest": {"strategy": "bin", "command": [str(program)]}}}
    )

    done = hvm("list", "--available")

    assert (done.code, done.out) == (1, "")
    assert done.err == f"hvm: hermes.latest.command ({program}) failed: no\n"


def test_a_latest_hook_program_must_print_a_version(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path, isolated_home: Path
) -> None:
    program = executable(isolated_home / "bin/latest-hermes", "#!/bin/sh\necho latest\n")
    write_hooks(
        isolated_home, {"hermes": {"latest": {"strategy": "bin", "command": [str(program)]}}}
    )

    done = hvm("list", "--available")

    assert (done.code, done.out) == (1, "")
    assert done.err == (
        f"hvm: hermes.latest.command ({program}) printed 'latest', which is not a Hermes version\n"
    )


def test_invalid_hooks_are_a_usage_error(
    live: LiveHermes, hvm: Hvm, project: Path, origin: Path, isolated_home: Path
) -> None:
    hooks = write_hooks(isolated_home, {"hermes": {"remote": ""}})

    done = hvm("list", "--available")

    assert (done.code, done.out) == (2, "")
    assert done.err == (
        f"hvm: {hooks}: hermes.remote must be a non-empty string that does not start with -\n"
    )
