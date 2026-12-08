"""Tests for the privacy check that Husky's pre-commit hook runs (story 01.3.2).

Every value the check must refuse is built at run time, and every invisible character comes from
chr() (LL-08), so that this file passes the check itself.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sysconfig
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CHECK = REPO / "scripts" / "privacy-check.sh"
HOOK = REPO / ".husky" / "pre-commit"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
AT = "@"
NO_REPLY = "12345+someone" + AT + "users.noreply.github.com"
HOME = "/" + "home/"
USERS = "/" + "Users/"
MAIL = "first.last" + AT + "corp-mail.org"
BOM = chr(0xFEFF)
BACKSLASH = chr(92)
# The characters with the Unicode property Bidi_Control.
BIDI = [0x061C, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x206A)]
RULE = "The rule: the lines a commit adds"

REFUSED = [
    (f"see {HOME}alice/notes.txt", f"a home path, {HOME}alice"),
    (f"cd {USERS}bob/src", f"a home path, {USERS}bob"),
    (f"HOME={HOME}carol", f"a home path, {HOME}carol"),
    (f"PATH=/usr/bin:{HOME}erin/.local/bin", f"a home path, {HOME}erin"),
    (f"open file://{HOME}frank/x", f"a home path, {HOME}frank"),
    (f"cmd >{HOME}grace/log.txt", f"a home path, {HOME}grace"),
    (f"{HOME}user is a placeholder, {HOME}dave. is not", f"a home path, {HOME}dave"),
    (f"write to {MAIL}", f"an e-mail address, {MAIL}"),
    (f"ssh deploy{AT}build-box.local", f"an e-mail address, deploy{AT}build-box.local"),
    (f"mail jo.fakename{AT}corp-mail.org", f"an e-mail address, jo.fakename{AT}corp-mail.org"),
    ("-----BEGIN " + "OPENSSH PRIVATE KEY-----", "a private key"),
    ("-----BEGIN " + "PRIVATE KEY-----", "a private key"),
    ("-----BEGIN " + "PGP PRIVATE KEY BLOCK-----", "a private key"),
    (BOM + "# a title", "a raw byte-order mark"),
    ("a" + BOM + "b", "a raw byte-order mark"),
]
TOKENS = [
    "ghp_" + "a1" * 18,
    "gho_" + "b2" * 18,
    "github_pat_" + "C3_" * 10,
    "glpat-" + "d4" * 10,
    "AKIA" + "QWERTYUIOPASDFGH",
    "ASIA" + "QWERTYUIOPASDFG1",
    "AIza" + "e5" * 17 + "E",
    "xoxb-" + "1" * 14,
    "sk-" + "proj-" + "f6" * 12,
    "sk-" + "ant-api03-" + "g7" * 12,
    "hf_" + "h8" * 17,
    "gsk_" + "i9" * 26,
    "xai-" + "j1" * 20,
    "npm_" + "k2" * 18,
    "pypi-" + "AgE" + "l3" * 20,
    "eyJ" + "hbGciOiJIUzI1NiJ9" + ".eyJ" + "zdWIiOiIxMjM0NTY3ODkwIn0" + "." + "m4" * 10,
    "1234567890" + ":AA" + "n5" * 16 + "N",
]
PASSING = [
    f"placeholders: {HOME}user/x, {HOME}u/x and {HOME}someone/x; a sentence ends at {HOME}someone.",
    f"made-up addresses: x{AT}example.invalid, a{AT}example.com, b{AT}example.org, "
    f"c{AT}example.net, d{AT}host.test, e{AT}mail.example.com, f{AT}box.localhost, g{AT}a.example",
    f"the project's addresses: {NO_REPLY}, noreply{AT}anthropic.com, noreply{AT}github.com, "
    f"git{AT}github.com:owner/repo.git",
    "made-up keys: FAKEKEY, "
    + ("sk-" + "FAKE" + "x1" * 12)
    + (", AKIA" + "IOSFODNN7EXAMPLE, ")
    + ("ghp_" + "EXAMPLE" + "a1" * 15),
    f"the escapes {BACKSLASH}ufeff and {BACKSLASH}u202e, not the characters",
    "package specs and file names: husky@9.1.7, react@18.3.1, @types/react, icon@2x.png",
    f"file names in a URL: https://example.invalid/a{AT}b.git, x{AT}y.lock, x{AT}y.webp",
    f"made-up credentials: https://user:ghp_...{AT}github.com, "
    f"https://user:ghp_FAKETOKEN123{AT}github.com",
    f"a home in a sandbox: $SBX{HOME}.hermes, ${{TMP}}{HOME}profiles, .{HOME}x, data{HOME}keys.txt",
    f"a dot directory: {HOME}.config, {USERS}.Trash",
    f"under a placeholder: ~/.hermes-lab/<version>{HOME}config.yaml, <trial>{HOME}cache",
    "-----BEGIN " + "PUBLIC KEY-----",
    "words, not keys: sk-learn-and-more-words-like-it, task-1234567890abcdefghijk",
]


def git(
    repo: Path, *args: str, author: str = NO_REPLY, locale: str = ""
) -> subprocess.CompletedProcess[str]:
    """Run git in `repo` with no global or system configuration, as a throwaway author."""
    env = {
        **({"LC_ALL": locale} if locale else {}),
        "PATH": "/usr/bin:/bin",
        "HOME": str(repo),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "someone",
        "GIT_AUTHOR_EMAIL": author,
        "GIT_COMMITTER_NAME": "someone",
        "GIT_COMMITTER_EMAIL": NO_REPLY,
    }
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A throwaway repository whose first commit, made before any check, holds a home path."""
    root = tmp_path / "repo"
    root.mkdir()
    assert git(root, "init", "-q").returncode == 0
    (root / "old.md").write_text(f"an old line with {HOME}alice/notes in it\n", encoding="utf-8")
    assert git(root, "add", "old.md").returncode == 0
    assert git(root, "commit", "-q", "-m", "docs(01.3.2): the first commit").returncode == 0
    return root


def stage(repo: Path, name: str, text: str | bytes) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")
    assert git(repo, "add", name).returncode == 0


def configure(repo: Path, settings: dict[str, str]) -> None:
    for key, value in settings.items():
        assert git(repo, "config", key, value).returncode == 0


def check(
    repo: Path, author: str = NO_REPLY, locale: str = ""
) -> subprocess.CompletedProcess[str]:
    """Run the check from the root of `repo`, as the hook does."""
    run_check = "alias.privacy=!sh " + str(CHECK)
    return git(repo, "-c", run_check, "privacy", author=author, locale=locale)


def findings(result: subprocess.CompletedProcess[str]) -> list[str]:
    """The lines of a refusal that name a file and a line."""
    return [line for line in result.stderr.splitlines() if re.match(r".+:[0-9]+: ", line)]


@pytest.mark.parametrize(("added", "what"), REFUSED)
def test_an_added_line_with_personal_or_hidden_data_is_refused_with_file_and_line(
    repo: Path, added: str, what: str
) -> None:
    stage(repo, "docs/notes.md", f"a first line\na second line\n{added}\n")

    result = check(repo)

    assert result.returncode == 1
    assert f"docs/notes.md:3: {what}" in result.stderr.splitlines()
    assert result.stderr.splitlines()[-1].startswith(RULE)


@pytest.mark.parametrize("token", TOKENS)
def test_an_added_key_or_token_is_refused(repo: Path, token: str) -> None:
    stage(repo, "config.md", f"token = {token}\n")

    result = check(repo)

    assert result.returncode == 1
    assert "config.md:1: a key or token" in result.stderr.splitlines()


@pytest.mark.parametrize("code", BIDI, ids=[f"U+{code:04X}" for code in BIDI])
def test_an_added_raw_bidi_control_character_is_refused(repo: Path, code: int) -> None:
    stage(repo, "app.py", f"print('safe')  # {chr(code)} a comment\n")

    result = check(repo)

    assert result.returncode == 1
    assert "app.py:1: a raw bidi control character" in result.stderr.splitlines()


@pytest.mark.parametrize("added", PASSING)
def test_placeholders_made_up_values_and_escapes_pass(repo: Path, added: str) -> None:
    stage(repo, "docs/notes.md", f"{added}\n")

    result = check(repo)

    assert result.returncode == 0, result.stderr


def test_only_the_lines_a_commit_adds_are_checked(repo: Path) -> None:
    # old.md already holds a home path; a commit that adds a clean line to it passes.
    stage(repo, "old.md", f"an old line with {HOME}alice/notes in it\na new clean line\n")

    result = check(repo)

    assert result.returncode == 0, result.stderr


def test_a_renamed_file_keeps_its_old_lines_unchecked(repo: Path) -> None:
    configure(repo, {"diff.renames": "false"})
    assert git(repo, "mv", "old.md", "moved.md").returncode == 0

    result = check(repo)

    assert result.returncode == 0, result.stderr


def test_a_deleted_file_adds_no_lines(repo: Path) -> None:
    assert git(repo, "rm", "-q", "old.md").returncode == 0

    result = check(repo)

    assert result.returncode == 0, result.stderr


def test_the_line_named_is_the_line_in_the_new_file(repo: Path) -> None:
    configure(repo, {"diff.interHunkContext": "3"})
    lines = [
        "a new first line",
        f"an old line with {HOME}alice/notes in it",
        "a clean line",
        f"and {HOME}zed/x on line four",
    ]
    stage(repo, "old.md", "\n".join(lines) + "\n")

    result = check(repo)

    assert findings(result) == [f"old.md:4: a home path, {HOME}zed"]


def test_every_finding_is_named_in_order(repo: Path) -> None:
    stage(repo, "a.md", f"{HOME}zed/x\n")
    stage(repo, "b.md", f"a clean line\n{MAIL}\n")

    result = check(repo)

    assert findings(result) == [
        f"a.md:1: a home path, {HOME}zed",
        f"b.md:2: an e-mail address, {MAIL}",
    ]


def test_every_home_path_and_address_on_a_line_is_named(repo: Path) -> None:
    other = "z" + AT + "corp-mail.org"
    stage(repo, "a.md", f"{HOME}zed/x and {HOME}amy/y; {MAIL} and {other}\n")

    result = check(repo)

    assert findings(result) == [
        f"a.md:1: a home path, {HOME}zed",
        f"a.md:1: a home path, {HOME}amy",
        f"a.md:1: an e-mail address, {MAIL}",
        f"a.md:1: an e-mail address, {other}",
    ]


def test_a_file_name_with_a_space_is_named_whole(repo: Path) -> None:
    stage(repo, "my notes.md", f"{HOME}zed/x\n")

    result = check(repo)

    assert findings(result) == [f"my notes.md:1: a home path, {HOME}zed"]


def test_a_file_name_with_other_letters_is_named_as_it_is(repo: Path) -> None:
    name = "caf" + chr(0xE9) + ".md"
    stage(repo, name, f"{HOME}zed/x\n")

    result = check(repo)

    assert findings(result) == [f"{name}:1: a home path, {HOME}zed"]


@pytest.mark.parametrize(
    "settings",
    [
        {"diff.mnemonicPrefix": "true"},
        {"diff.noprefix": "true"},
        {"diff.external": "true"},
        {"color.diff": "always"},
        {"diff.hide.textconv": "true"},
    ],
    ids=["mnemonicPrefix", "noprefix", "external", "color", "textconv"],
)
def test_the_users_diff_settings_neither_hide_nor_misname_a_finding(
    repo: Path, settings: dict[str, str]
) -> None:
    configure(repo, settings)
    (repo / ".gitattributes").write_text("*.md diff=hide\n", encoding="utf-8")
    stage(repo, "b/notes.md", f"a line\n{HOME}zed/x\n")

    result = check(repo)

    assert findings(result) == [f"b/notes.md:2: a home path, {HOME}zed"]


def test_an_added_line_that_looks_like_a_file_header_is_read_as_a_line(repo: Path) -> None:
    # In the diff, the second line reads "+++ b/evil.md", like the header of another file.
    stage(repo, "a.md", f"x\n++ b/evil.md\n{HOME}zed/x\n")

    result = check(repo)

    assert findings(result) == [f"a.md:3: a home path, {HOME}zed"]


def test_a_line_that_is_not_utf8_is_still_read(repo: Path) -> None:
    stage(repo, "notes.md", b"caf\xe9 " + f"{HOME}zed/x\n".encode())

    result = check(repo, locale="C.UTF-8")

    assert findings(result) == [f"notes.md:1: a home path, {HOME}zed"]


def test_an_author_e_mail_that_is_not_a_no_reply_address_is_refused(repo: Path) -> None:
    stage(repo, "notes.md", "a clean line\n")

    result = check(repo, author="someone" + AT + "example.net")

    assert result.returncode == 1
    assert (
        f"the author e-mail <someone{AT}example.net> is not a GitHub no-reply address"
        in result.stderr
    )
    assert result.stderr.splitlines()[-1].startswith(RULE)


def test_a_refusal_prints_no_control_characters(repo: Path) -> None:
    stage(repo, "notes.md", "a clean line\n")

    result = check(repo, author="x" + chr(27) + "[2J" + AT + "example.net")

    assert result.returncode == 1
    assert chr(27) not in result.stderr


def test_the_check_takes_no_arguments() -> None:
    result = subprocess.run(
        ["sh", str(CHECK), "extra"], cwd=REPO, capture_output=True, text=True, check=False
    )

    assert result.returncode == 2
    assert result.stderr.startswith("usage: sh scripts/privacy-check.sh")


@pytest.fixture
def hooked(repo: Path, tmp_path: Path) -> Path:
    """`repo` with the check and its hook, run as Husky's wrapper runs it."""
    (repo / "scripts").mkdir()
    shutil.copy(CHECK, repo / "scripts" / "privacy-check.sh")
    (repo / ".husky").mkdir()
    shutil.copy(HOOK, repo / ".husky" / "pre-commit")
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    (hooks / "pre-commit").write_text("#!/bin/sh\nexec sh .husky/pre-commit\n", encoding="utf-8")
    (hooks / "pre-commit").chmod(0o755)
    assert git(repo, "config", "core.hooksPath", str(hooks)).returncode == 0
    return repo


def test_the_hook_refuses_a_commit_that_adds_a_home_path_with_a_made_up_user_name(
    hooked: Path,
) -> None:
    stage(hooked, "notes.md", f"a line\nsee {HOME}zed/notes.txt\n")

    result = git(hooked, "commit", "-q", "-m", "docs(01.3.2): a home path")

    assert result.returncode != 0
    assert f"notes.md:2: a home path, {HOME}zed" in result.stderr.splitlines()
    subject = git(hooked, "log", "-1", "--format=%s").stdout.strip()
    assert subject == "docs(01.3.2): the first commit"


def test_the_hook_lets_a_clean_commit_through(hooked: Path) -> None:
    stage(hooked, "notes.md", "a clean line\n")

    result = git(hooked, "commit", "-q", "-m", "docs(01.3.2): a clean line")

    assert result.returncode == 0, result.stderr


def test_the_hook_checks_only_what_a_partial_commit_takes(hooked: Path) -> None:
    stage(hooked, "dirty.md", f"{HOME}zed/x\n")
    stage(hooked, "clean.md", "a clean line\n")

    result = git(hooked, "commit", "-q", "-m", "docs(01.3.2): the clean file", "--", "clean.md")

    assert result.returncode == 0, result.stderr
    assert git(hooked, "log", "-1", "--format=%s").stdout.strip() == "docs(01.3.2): the clean file"


def test_the_pre_commit_hook_runs_the_check() -> None:
    assert HOOK.read_text(encoding="utf-8") == "sh scripts/privacy-check.sh\n"


@pytest.mark.parametrize("script", [CHECK, HOOK], ids=["check", "hook"])
def test_the_check_and_the_hook_pass_shellcheck(script: Path) -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"

    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(script)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
