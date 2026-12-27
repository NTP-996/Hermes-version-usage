"""Story 01.7.1: the CI workflow, read as text, as no YAML parser comes with the dev dependencies.

The run on GitHub is the story's real test. These keep the workflow from losing what the story
asks of it: actions pinned to a full commit, read-only permissions, the whole history, the push gate
with every shell, the check of skipped tests, both audits and the re-check of the commits.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"
README = REPO / "README.md"
PYTHON = (REPO / ".python-version").read_text(encoding="utf-8").strip()
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"


def text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def step(name: str) -> str:
    """The text of the one step whose name starts with `name`."""
    steps = ["- " + part for part in re.split(r"(?m)^      - ", text())[1:]]
    found = [each for each in steps if each.startswith(f"- name: {name}")]
    assert len(found) == 1, f"{len(found)} steps are named {name!r}"
    return found[0]


def test_ci_runs_on_every_push_and_pull_request() -> None:
    assert "\non:\n  push:\n  pull_request:\n" in text()


def test_the_workflow_may_only_read_the_repository() -> None:
    assert "\npermissions:\n  contents: read\n" in text()
    assert "write" not in text()


def test_every_action_is_pinned_to_a_full_commit_with_its_version() -> None:
    uses = [line.strip() for line in text().splitlines() if "uses:" in line]

    assert len(uses) == 3
    for line in uses:
        assert re.fullmatch(rf"uses: [\w.-]+/[\w.-]+@[0-9a-f]{{40}} # v{VERSION}", line), line


def test_ci_runs_on_a_named_ubuntu_release() -> None:
    assert "    runs-on: ubuntu-24.04\n" in text()


def test_the_checkout_takes_the_whole_history_and_keeps_no_credentials() -> None:
    checkout = step("Check out")

    assert "uses: actions/checkout@" in checkout
    assert "fetch-depth: 0\n" in checkout
    assert "persist-credentials: false\n" in checkout


def test_every_shell_is_installed_and_required() -> None:
    shells = step("Install the shells")

    assert '      HVM_REQUIRE_ALL_SHELLS: "1"\n' in text()
    assert (
        "apt-get install -y -qq --no-install-recommends fish elvish zsh busybox strace\n" in shells
    )
    assert "for tool in bash dash zsh busybox fish elvish pwsh strace; do" in shells


def test_node_pnpm_uv_and_python_are_the_pinned_ones() -> None:
    volta = step("Set up Volta")
    uv = step("Set up uv")

    assert re.search(rf"\n          volta-version: {VERSION}\n", volta)
    assert "node-version" not in volta  # the node that package.json pins
    assert '      VOLTA_FEATURE_PNPM: "1"\n' in text()
    pins = step("Install node and pnpm")  # Volta installs pnpm only once a default node is set
    assert 'volta install "node@$(jq -r .volta.node package.json)"\n' in pins
    assert 'volta install "pnpm@$(jq -r .volta.pnpm package.json)"\n' in pins
    assert pins.index("node@") < pins.index("pnpm@")
    assert re.search(rf"\n          version: {VERSION}\n", uv)
    assert f'\n          python-version: "{PYTHON}"\n' in uv  # what uv takes everywhere else
    assert "\n          require-checksums: true\n" in uv


def test_an_older_python_is_on_the_path_for_the_test_that_hvm_refuses_one() -> None:
    older = step("Install an older Python")

    assert "uv python install 3.11\n" in older
    assert 'uv python dir --bin >> "$GITHUB_PATH"\n' in older


def test_the_dependencies_come_from_the_lockfiles() -> None:
    install = step("Install the dependencies")

    assert "  pnpm install --frozen-lockfile\n" in install
    assert "  uv sync --frozen\n" in install
    assert '} 2>&1 | tee "$RUNNER_TEMP/ci-install.log"\n' in install


def test_ci_runs_the_push_gate_then_fails_on_a_skip_it_does_not_expect() -> None:
    assert 'run: pnpm run gate:push 2>&1 | tee "$RUNNER_TEMP/ci-gate.log"\n' in step(
        "The push gate"
    )
    assert (
        'run: uv run --frozen sh scripts/ci-skips.sh 2>&1 | tee "$RUNNER_TEMP/ci-skips.log"\n'
        in (step("Every skipped test"))
    )


def test_both_audits_fail_on_a_known_vulnerability() -> None:
    python = step("Audit the Python dependencies")

    assert 'run: pnpm audit 2>&1 | tee "$RUNNER_TEMP/ci-audit-node.log"\n' in step(
        "Audit the Node dependencies"
    )
    assert "uv export --frozen --format requirements-txt --all-groups --no-emit-project" in python
    assert re.search(rf"uvx pip-audit@{VERSION} ", python)
    assert (
        '--disable-pip --require-hashes --strict 2>&1 | tee "$RUNNER_TEMP/ci-audit-python.log"\n'
        in python
    )


def test_the_commits_that_main_lacks_are_rechecked_on_a_push_and_a_pull_request_alike() -> None:
    """R-064: the commits that main does not hold yet, so main's own commits are never re-checked,
    whatever branch a pull request targets. Main's remote-tracking branch by its full name: a
    branch or a tag named origin/main cannot stand in for it."""
    recheck = step("Re-check the commits")

    assert "          BASE: refs/remotes/origin/main\n" in recheck
    assert "base.sha" not in recheck
    assert (
        "HEAD_COMMIT: ${{ github.event_name == 'pull_request'"
        " && github.event.pull_request.head.sha || github.sha }}\n" in recheck
    )
    assert (
        'run: sh scripts/recheck-commits.sh "$BASE" "$HEAD_COMMIT" 2>&1'
        ' | tee "$RUNNER_TEMP/ci-recheck.log"\n' in recheck
    )


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("Re-check the commits", "recheck"),
        ("Install the dependencies", "install"),
        ("The push gate", "gate"),
        ("Every skipped test", "skips"),
        ("Audit the Node dependencies", "audit-node"),
        ("Audit the Python dependencies", "audit-python"),
    ],
)
def test_each_check_keeps_its_log_under_its_step_id(name: str, key: str) -> None:
    logged = step(name)

    assert f"        id: {key}\n" in logged
    assert f'2>&1 | tee "$RUNNER_TEMP/ci-{key}.log"\n' in logged


def test_a_failed_check_fails_its_step_although_its_output_goes_through_tee() -> None:
    """`tee` succeeds, so only `pipefail` passes a check's failure on to its step. GitHub runs a
    step with `bash --noprofile --norc -eo pipefail` when its shell is named `bash`, and with
    `bash -e` when no shell is named: a failed gate or audit would then pass."""
    jobs = text().split("\njobs:\n", 1)[1]

    assert "\ndefaults:\n  run:\n    shell: bash\n" in text()
    assert not re.search(r"(?m)^ +shell:", jobs), "a job or a step names a shell of its own"


OVERRIDES = [
    "continue-on-error",  # a failed step or job would pass
    "|| true",
    "|| :",
    "set +",  # set +e, set +o pipefail
    "--ignore",  # pnpm audit --ignore…, pip-audit --ignore-vuln
    "--audit-level",
    "--prod",  # pnpm audit would leave out the dev dependencies
    "--no-dev",  # uv export would leave out the dev dependencies
    "--no-group",
    "--only-",
    "--no-default-groups",
    "FORCE_COLOR",  # colour, which once hid a skip from the skip check
    "PY_COLORS",
    "PYTEST_ADDOPTS",
]


@pytest.mark.parametrize("override", OVERRIDES)
def test_no_line_lets_a_failed_check_pass(override: str) -> None:
    """The tests above hold the lines they name; a line that overrides one must not stand at all."""
    assert override not in text()


def test_only_the_last_step_runs_on_a_condition() -> None:
    assert re.findall(r"(?m)^ +if: .*$", text()) == ["        if: failure()"]


def test_the_recheck_comes_right_after_the_checkout() -> None:
    """No step before it could move main's remote-tracking branch, and with it the range."""
    names = re.findall(r"(?m)^      - name: (.+)$", text())

    assert names[:2] == [
        "Check out the whole history, for the re-checks",
        "Re-check the commits that main does not hold yet",
    ]


def test_no_audit_setting_in_package_json_ignores_a_vulnerability() -> None:
    assert "auditConfig" not in (REPO / "package.json").read_text(encoding="utf-8")


def test_a_failure_shows_the_end_of_the_failed_checks_log_where_anyone_can_read_it() -> None:
    """The log of a public repository's run needs a sign-in; its annotations do not (R-067)."""
    shown = step("On a failure")

    assert "        if: failure()\n" in shown
    assert "          STEPS: ${{ toJSON(steps) }}\n" in shown
    assert 'select(.value.outcome == "failure")' in shown
    assert 'log="$RUNNER_TEMP/ci-$key.log"' in shown
    assert "tail -n 150" in shown
    assert 'printf "::error title=%s::%s\\n", name, text' in shown
    assert text().rstrip().endswith(shown.rstrip())  # the last step: it sees every outcome


def annotate(log: str) -> str:
    """What the failure step's awk program prints for a log: one workflow command."""
    found = re.search(r"awk -v name=\"\$key\" '(.*?)'", step("On a failure"), re.DOTALL)
    assert found, "the failure step runs no awk program"
    return subprocess.run(
        ["awk", "-v", "name=gate", found.group(1)],
        input=log,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def message(annotation: str) -> str:
    """The annotation's text as GitHub shows it."""
    assert annotation.startswith("::error title=gate::")
    assert annotation.count("\n") == 1, "more than one workflow command"
    data = annotation.removeprefix("::error title=gate::").removesuffix("\n")
    return data.replace("%0D", "\r").replace("%0A", "\n").replace("%25", "%")


@pytest.mark.slow
def test_the_annotation_keeps_the_end_of_a_long_log_in_what_github_keeps() -> None:
    """GitHub keeps the first 4,096 characters of an annotation, and the end of the log is where
    pytest names what failed (R-067): the annotation starts at a whole line, ends with the log."""
    lines = [f"{n:03} " + "x" * 96 for n in range(149)] + ["1 failed, 2955 passed in 31.00s"]

    shown = message(annotate("\n".join(lines) + "\n"))

    assert len(shown) <= 4096
    assert shown.endswith("\n1 failed, 2955 passed in 31.00s\n")
    assert shown.split("\n")[0] in lines


@pytest.mark.slow
def test_the_annotation_keeps_the_end_of_a_line_too_long_for_it() -> None:
    shown = message(annotate("a short line\n" + "y" * 5000 + "the end\n"))

    assert len(shown) <= 4096
    assert shown.endswith("ythe end\n")


@pytest.mark.slow
def test_the_annotation_escapes_percent_signs_and_carriage_returns() -> None:
    assert annotate("50% done\r\nfailed\n") == "::error title=gate::50%25 done%0D%0Afailed%0A\n"


def test_the_readme_shows_the_ci_status_of_the_working_branch() -> None:
    assert "/actions/workflows/ci.yml/badge.svg?branch=hvm-r1)" in README.read_text(
        encoding="utf-8"
    )
