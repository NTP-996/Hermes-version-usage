"""Tests for hvm.core.doctor: the findings doctor reports for the facts it gathered.

Each test starts from the facts of a healthy setup, changes one of them, and checks the finding
that change must produce: its status, the file, folder or version it names, and the fix.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from hvm.core.doctor import (
    Facts,
    Finding,
    LiveFacts,
    PathEntry,
    Settings,
    ShimFile,
    StartupFile,
    Unavailable,
    diagnose,
)
from hvm.core.drift import LiveRecord
from hvm.core.identity import LiveIdentity

HEAD = "8fc0374447313e276f6b9a2764bfc750190c966a"
OLD_HEAD = "0123456789abcdef0123456789abcdef01234567"
CHECKOUT = "/h/.hermes/hermes-agent"
BIN = "/h/.hvm/bin"
HVM_JSON = "/h/.hvm/hvm.json"
SHIM = '#!/bin/sh\n# hvm-shim v1\nexec /h/.hermes/hermes-agent/.hermes/bin/hermes "$@"\n'
OLD_SHIM = '#!/bin/sh\n# hvm-shim v1\nexec /elsewhere/.hermes/bin/hermes "$@"\n'
BODY = ('export HVM_HOME="$HOME/.hvm"', 'export PATH="$HVM_HOME/bin:$PATH"')
BLOCK = (
    "# >>> hvm (Hermes version manager) >>>\n"
    'export HVM_HOME="$HOME/.hvm"\n'
    'export PATH="$HVM_HOME/bin:$PATH"\n'
    "# <<< hvm <<<\n"
)
STAMP = json.dumps(
    {
        "commit": HEAD,
        "dirty": False,
        "source": "git",
        "distribution": None,
        "updateMechanism": "self",
        "displayVersion": "0.23.4",
    },
    indent=2,
)
IDENTITY = LiveIdentity(head=HEAD, version="v0.23.4", source="tag", shim_version="v0.23.4")
LIVE = LiveFacts(checkout=CHECKOUT, home="/h/.hermes", stamp_text=STAMP, identity=IDENTITY)
SETTINGS = Settings(
    python="/usr/bin/python3", python_runs=True, checkout=CHECKOUT, home="/h/.hermes"
)

HEALTHY = Facts(
    live=LIVE,
    hvm_json=HVM_JSON,
    settings=SETTINGS,
    shim_folder=BIN,
    shims=tuple(
        ShimFile(tool=tool, path=f"{BIN}/{tool}", text=SHIM, executable=True)
        for tool in ("hermes", "hermes-acp", "hermes-agent")
    ),
    expected_shim=SHIM,
    path=(
        PathEntry(folder=BIN, is_shim_folder=True, has_hermes=True),
        PathEntry(folder="/h/.local/bin", is_shim_folder=False, has_hermes=True),
        PathEntry(folder="/usr/bin", is_shim_folder=False, has_hermes=False),
    ),
    shell_program="/bin/bash",
    shell="bash",
    startup_files=(
        StartupFile("/h/.bashrc", "alias ll='ls -l'\n" + BLOCK),
        StartupFile("/h/.profile", BLOCK),
    ),
    block_body=BODY,
    record=LiveRecord(head=HEAD, version="v0.23.4", seen_at=1_795_000_000.0),
)


def found(facts: Facts, check: str) -> Finding:
    """The one finding of `check` among the findings for `facts`."""
    matching = [finding for finding in diagnose(facts) if finding.id == check]
    assert len(matching) == 1, diagnose(facts)
    return matching[0]


def shims(**texts: str | None) -> tuple[ShimFile, ...]:
    """The healthy shims, with the text of some tools changed (None: the file is missing)."""
    return tuple(
        replace(shim, text=texts.get(shim.tool.replace("-", "_"), shim.text))
        for shim in HEALTHY.shims
    )


# --- all checks -----------------------------------------------------------------------------


def test_a_healthy_setup_passes_every_check_in_order() -> None:
    findings = diagnose(HEALTHY)

    assert [finding.id for finding in findings] == [
        "live",
        "config",
        "shims",
        "path",
        "rc",
        "stamp",
        "drift",
    ]
    assert {finding.status for finding in findings} == {"ok"}
    assert all(finding.fix is None for finding in findings)


# --- the live install -----------------------------------------------------------------------


def test_the_live_install_is_named_when_supported() -> None:
    finding = found(HEALTHY, "live")

    assert finding.status == "ok"
    assert CHECKOUT in finding.message


def test_an_unsupported_live_install_fails_with_the_reason() -> None:
    stamp = STAMP.replace('"distribution": null', '"distribution": "nix"')
    facts = replace(HEALTHY, live=replace(LIVE, stamp_text=stamp))

    finding = found(facts, "live")

    assert finding.status == "fail"
    assert CHECKOUT in finding.message
    assert "sealed or packaged installs (distribution=nix) are not supported" in finding.message


def test_a_live_install_without_a_stamp_fails() -> None:
    facts = replace(HEALTHY, live=replace(LIVE, stamp_text=None))

    finding = found(facts, "live")

    assert finding.status == "fail"
    assert "installs without an install-stamp.json are not supported" in finding.message


def test_a_live_install_that_was_not_found_fails_and_skips_what_needs_it() -> None:
    reason = "cannot find the live Hermes: /h/.local/bin/hermes does not exist"
    facts = replace(HEALTHY, live=Unavailable(reason), expected_shim=None)

    findings = diagnose(facts)

    assert findings[0] == Finding("live", "fail", reason)
    assert [finding.id for finding in findings] == ["live", "config", "shims", "path", "rc"]
    assert found(facts, "shims").status == "ok"  # present and marked; "current" is unknown
    assert found(facts, "config").status == "ok"  # nothing to compare the record with


# --- hvm.json -------------------------------------------------------------------------------


def test_without_hvm_json_hvm_is_not_set_up() -> None:
    finding = found(replace(HEALTHY, settings=None), "config")

    assert finding.status == "fail"
    assert HVM_JSON in finding.message
    assert finding.fix == "run hvm setup"


def test_an_unusable_hvm_json_fails_with_its_problem() -> None:
    reason = f"{HVM_JSON}: not valid JSON (Expecting value: line 1 column 1 (char 0))"

    finding = found(replace(HEALTHY, settings=Unavailable(reason)), "config")

    assert finding.status == "fail"
    assert finding.message == reason
    assert finding.fix == "run hvm setup"


def test_hvm_json_for_another_live_install_is_a_warning() -> None:
    settings = replace(SETTINGS, checkout="/old/.hermes/hermes-agent", home="/old/.hermes")

    finding = found(replace(HEALTHY, settings=settings), "config")

    assert finding.status == "warn"
    assert "/old/.hermes/hermes-agent" in finding.message
    assert CHECKOUT in finding.message
    assert finding.fix == "run hvm setup"


def test_hvm_json_naming_a_python_that_does_not_run_is_a_warning() -> None:
    settings = replace(SETTINGS, python="/opt/gone/python3", python_runs=False)

    finding = found(replace(HEALTHY, settings=settings), "config")

    assert finding.status == "warn"
    assert "/opt/gone/python3" in finding.message
    assert finding.fix == "run hvm setup --python PATH"


def test_several_hvm_json_problems_are_reported_together() -> None:
    settings = Settings(
        python="/opt/gone/python3", python_runs=False, checkout="/old/hermes-agent", home="/old"
    )

    finding = found(replace(HEALTHY, settings=settings), "config")

    assert finding.status == "warn"
    assert "/opt/gone/python3" in finding.message
    assert "/old/hermes-agent" in finding.message
    assert finding.fix == "run hvm setup --python PATH; run hvm setup"


# --- the shims ------------------------------------------------------------------------------


def test_a_missing_shim_fails_and_doctor_fix_restores_it() -> None:
    finding = found(replace(HEALTHY, shims=shims(hermes_acp=None)), "shims")

    assert finding.status == "fail"
    assert f"{BIN}/hermes-acp is missing" in finding.message
    assert f"{BIN}/hermes " not in finding.message
    assert finding.fix == "run hvm doctor --fix"


def test_a_file_that_is_not_an_hvm_shim_fails_and_is_never_overwritten() -> None:
    foreign = '#!/bin/sh\nexec /h/.hermes/hermes-agent/.hermes/bin/hermes "$@"\n'

    finding = found(replace(HEALTHY, shims=shims(hermes=foreign)), "shims")

    assert finding.status == "fail"
    assert f"{BIN}/hermes is not an hvm shim" in finding.message
    assert finding.fix == f"move {BIN}/hermes away, then run hvm doctor --fix"


def test_a_shim_that_cannot_run_fails() -> None:
    not_executable = tuple(
        replace(shim, executable=shim.tool != "hermes-agent") for shim in HEALTHY.shims
    )

    finding = found(replace(HEALTHY, shims=not_executable), "shims")

    assert finding.status == "fail"
    assert f"{BIN}/hermes-agent is not executable" in finding.message
    assert finding.fix == "run hvm doctor --fix"


def test_an_out_of_date_shim_is_a_warning() -> None:
    finding = found(replace(HEALTHY, shims=shims(hermes=OLD_SHIM)), "shims")

    assert finding.status == "warn"
    assert f"{BIN}/hermes is out of date" in finding.message
    assert finding.fix == "run hvm doctor --fix"


def test_the_worst_shim_problem_sets_the_status_and_every_problem_is_named() -> None:
    finding = found(replace(HEALTHY, shims=shims(hermes=OLD_SHIM, hermes_agent=None)), "shims")

    assert finding.status == "fail"
    assert f"{BIN}/hermes is out of date" in finding.message
    assert f"{BIN}/hermes-agent is missing" in finding.message
    assert finding.fix == "run hvm doctor --fix"


def test_shims_are_not_compared_when_their_expected_text_is_unknown() -> None:
    facts = replace(HEALTHY, shims=shims(hermes=OLD_SHIM), expected_shim=None)

    assert found(facts, "shims").status == "ok"


def test_current_shims_name_their_folder() -> None:
    finding = found(HEALTHY, "shims")

    assert finding.status == "ok"
    assert BIN in finding.message


# --- PATH -----------------------------------------------------------------------------------


def entry(folder: str, *, shim: bool = False, hermes: bool = False) -> PathEntry:
    return PathEntry(folder=folder, is_shim_folder=shim, has_hermes=hermes)


@pytest.mark.parametrize(
    "path",
    [
        pytest.param((entry(BIN, shim=True, hermes=True),), id="only the shim folder"),
        pytest.param(
            (
                entry("/usr/bin"),
                entry(BIN, shim=True, hermes=True),
                entry("/h/.local/bin", hermes=True),
            ),
            id="other hermes after the shims",
        ),
        pytest.param(
            (entry(BIN, shim=True), entry("/h/.local/bin", hermes=True)),
            id="shim file missing, its folder still comes first",
        ),
    ],
)
def test_the_shim_folder_before_every_other_hermes_passes(path: tuple[PathEntry, ...]) -> None:
    finding = found(replace(HEALTHY, path=path), "path")

    assert finding.status == "ok"
    assert BIN in finding.message


def test_another_hermes_before_the_shims_fails_and_names_its_folder() -> None:
    path = (
        entry("/usr/bin"),
        entry("/h/.local/bin", hermes=True),
        entry(BIN, shim=True, hermes=True),
    )

    finding = found(replace(HEALTHY, path=path), "path")

    assert finding.status == "fail"
    assert "/h/.local/bin" in finding.message
    assert BIN in finding.message
    assert finding.fix is not None
    assert "/h/.local/bin" in finding.fix


def test_a_shim_folder_missing_from_path_is_a_warning() -> None:
    path = (entry("/h/.local/bin", hermes=True), entry("/usr/bin"))

    finding = found(replace(HEALTHY, path=path), "path")

    assert finding.status == "warn"
    assert f"{BIN} is not on PATH" in finding.message
    assert finding.fix is not None


# --- shell startup files --------------------------------------------------------------------


def test_startup_files_with_the_current_block_pass() -> None:
    finding = found(HEALTHY, "rc")

    assert finding.status == "ok"
    assert "/h/.bashrc" in finding.message
    assert "/h/.profile" in finding.message


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        pytest.param(None, "/h/.profile has no hvm block", id="missing file"),
        pytest.param("export EDITOR=vi\n", "/h/.profile has no hvm block", id="no block"),
        pytest.param(
            BLOCK.replace('"$HOME/.hvm"', '"/old/hvm"'),
            "the hvm block in /h/.profile is out of date",
            id="old block",
        ),
    ],
)
def test_a_startup_file_without_the_current_block_is_a_warning(
    text: str | None, problem: str
) -> None:
    files = (HEALTHY.startup_files[0], StartupFile("/h/.profile", text))

    finding = found(replace(HEALTHY, startup_files=files), "rc")

    assert finding.status == "warn"
    assert problem in finding.message
    assert "/h/.bashrc" not in finding.message
    assert finding.fix == "run hvm setup --shell bash"


def test_a_crlf_block_is_out_of_date_for_a_shell_that_reads_lf_only() -> None:
    """bash would take each CR for part of a line; setup rewrites the block with LF."""
    files = (HEALTHY.startup_files[0], StartupFile("/h/.profile", BLOCK.replace("\n", "\r\n")))

    finding = found(replace(HEALTHY, startup_files=files), "rc")

    assert finding.status == "warn"
    assert finding.message == "the hvm block in /h/.profile is out of date"


def test_a_crlf_block_is_current_in_a_powershell_profile() -> None:
    profile = "/h/.config/powershell/Microsoft.PowerShell_profile.ps1"
    body = (
        '$env:HVM_HOME = "$env:HOME/.hvm"',
        '$env:PATH = "$env:HVM_HOME/bin" + [IO.Path]::PathSeparator + $env:PATH',
    )
    block = "".join(
        f"{line}\r\n" for line in ("# >>> hvm (Hermes version manager) >>>", *body, "# <<< hvm <<<")
    )
    facts = replace(
        HEALTHY,
        shell_program="/usr/bin/pwsh",
        shell="powershell",
        startup_files=(StartupFile(profile, "Set-Alias ll Get-ChildItem\r\n" + block),),
        block_body=body,
    )

    assert found(facts, "rc").status == "ok"


def test_an_unsupported_login_shell_is_a_warning() -> None:
    facts = replace(
        HEALTHY, shell_program="/usr/bin/tcsh", shell=None, startup_files=(), block_body=()
    )

    finding = found(facts, "rc")

    assert finding.status == "warn"
    assert "/usr/bin/tcsh" in finding.message
    assert finding.fix is not None
    assert BIN in finding.fix


def test_an_unset_shell_variable_is_a_warning() -> None:
    facts = replace(HEALTHY, shell_program="", shell=None, startup_files=(), block_body=())

    finding = found(facts, "rc")

    assert finding.status == "warn"
    assert "SHELL" in finding.message


# --- the live version the shims see ---------------------------------------------------------


def with_identity(identity: LiveIdentity | Unavailable) -> Facts:
    return replace(HEALTHY, live=replace(LIVE, identity=identity))


def test_shims_that_see_the_live_version_pass() -> None:
    finding = found(HEALTHY, "stamp")

    assert finding.status == "ok"
    assert "v0.23.4" in finding.message


@pytest.mark.parametrize(
    ("shim_version", "shown"),
    [
        pytest.param("v0.23.3", "v0.23.3", id="older stamp"),
        pytest.param("", "unknown", id="no stamp"),
    ],
)
def test_shims_that_see_another_version_than_the_live_one_warn(
    shim_version: str, shown: str
) -> None:
    facts = with_identity(replace(IDENTITY, shim_version=shim_version))

    finding = found(facts, "stamp")

    assert finding.status == "warn"
    assert shown in finding.message
    assert "v0.23.4" in finding.message
    assert finding.fix is not None


def test_shims_that_see_a_release_the_live_checkout_is_not_at_warn() -> None:
    facts = with_identity(LiveIdentity(OLD_HEAD, None, "none", "v0.23.4"))

    finding = found(facts, "stamp")

    assert finding.status == "warn"
    assert "v0.23.4" in finding.message
    assert OLD_HEAD[:12] in finding.message


def test_a_live_checkout_between_releases_passes() -> None:
    facts = with_identity(LiveIdentity(OLD_HEAD, None, "none", "v0.23.4+5.g0123456"))

    finding = found(facts, "stamp")

    assert finding.status == "ok"
    assert OLD_HEAD[:12] in finding.message


def test_a_live_checkout_git_cannot_read_is_a_warning_and_skips_drift() -> None:
    reason = "git rev-parse failed in /h/.hermes/hermes-agent: fatal: not a git repository"
    facts = with_identity(Unavailable(reason))

    findings = diagnose(facts)

    assert [finding.id for finding in findings][-1] == "stamp"
    assert findings[-1].status == "warn"
    assert reason in findings[-1].message


# --- drift ----------------------------------------------------------------------------------


def test_no_record_of_the_live_install_is_not_a_problem() -> None:
    assert found(replace(HEALTHY, record=None), "drift").status == "ok"


def test_a_live_install_that_did_not_move_passes() -> None:
    finding = found(HEALTHY, "drift")

    assert finding.status == "ok"
    assert "v0.23.4" in finding.message


def test_a_live_install_that_moved_outside_hvm_is_a_warning_naming_both_versions() -> None:
    record = LiveRecord(head=OLD_HEAD, version="v0.23.3", seen_at=1_794_000_000.0)

    finding = found(replace(HEALTHY, record=record), "drift")

    assert finding == Finding(
        "drift", "warn", "the live Hermes moved from v0.23.3 to v0.23.4 outside hvm"
    )


def test_a_move_between_unknown_versions_names_the_commits() -> None:
    """In the words of the warning the other commands print (hvm.usecases.live)."""
    record = LiveRecord(head=OLD_HEAD, version=None, seen_at=1_794_000_000.0)
    facts = with_identity(LiveIdentity(HEAD, None, "none", ""))

    finding = found(replace(facts, record=record), "drift")

    assert finding.status == "warn"
    assert finding.message == (
        f"the live Hermes moved from commit {OLD_HEAD[:12]} to commit {HEAD[:12]} outside hvm"
    )


def test_a_move_between_two_commits_of_one_release_names_the_commits_too() -> None:
    record = LiveRecord(head=OLD_HEAD, version="v0.23.4", seen_at=1_794_000_000.0)

    finding = found(replace(HEALTHY, record=record), "drift")

    assert finding.message == (
        f"the live Hermes moved from v0.23.4 (commit {OLD_HEAD[:12]})"
        f" to v0.23.4 (commit {HEAD[:12]}) outside hvm"
    )
