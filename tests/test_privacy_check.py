"""Tests for the privacy check that Husky's pre-commit hook runs (story 01.3.2).

Every value the check must refuse is built at run time, and every invisible character comes from
chr(), so that this file passes the check itself.
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sysconfig
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CHECK = REPO / "scripts" / "privacy-check.sh"
HOOK = REPO / ".husky" / "pre-commit"
MERGE_HOOK = REPO / ".husky" / "pre-merge-commit"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
AT = "@"
NO_REPLY = "12345+someone" + AT + "users.noreply.github.com"
# What GitHub writes: [<id>+]<login>@users.noreply.github.com, a bot's login ending in [bot].
GENUINE_NO_REPLY = [
    NO_REPLY,
    "someone" + AT + "users.noreply.github.com",
    "12345+some-one" + AT + "users.noreply.github.com",
    "41898282+github-actions[bot]" + AT + "users.noreply.github.com",
]
# Addresses that only end like one, and carry another address with them.
FORGED_NO_REPLY = [
    "someone" + AT + "example.net" + AT + "users.noreply.github.com",
    "someone" + AT + "example.net 1+someone" + AT + "users.noreply.github.com",
]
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
    (f"<string>{USERS}alice/.hermes/venv/bin/python</string>", f"a home path, {USERS}alice"),
    (f"results in <code>{HOME}alice/.hermes/lab</code>", f"a home path, {HOME}alice"),
    (f"<root>{HOME}alice/x</root>", f"a home path, {HOME}alice"),
    (f"gcc -I{HOME}alice/include -c x.c", f"a home path, {HOME}alice"),
    (f"docker run -v{HOME}alice/data:/data img", f"a home path, {HOME}alice"),
    (f"realpath gives /var{HOME}alice/x", f"a home path, {HOME}alice"),
    (f"cd /mnt/c{USERS}alice/projects", f"a home path, {USERS}alice"),
    (f"wrote ...{HOME}alice/.hermes/state", f"a home path, {HOME}alice"),
    (f"{HOME}user is a placeholder, {HOME}dave. is not", f"a home path, {HOME}dave"),
    (f"write to {MAIL}", f"an e-mail address, {MAIL}"),
    (f"ssh deploy{AT}build-box.local", f"an e-mail address, deploy{AT}build-box.local"),
    (f"mail jo.fakename{AT}corp-mail.org", f"an e-mail address, jo.fakename{AT}corp-mail.org"),
    (f"so on...jo.doe{AT}corp-mail.org", f"an e-mail address, jo.doe{AT}corp-mail.org"),
    (f"logs/alice{AT}corp-mail.org.log", f"an e-mail address, alice{AT}corp-mail.org.log"),
    (
        "GET /api?email=alice" + "%40" + "corp-mail.org",
        f"an e-mail address, alice{AT}corp-mail.org",
    ),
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
    "https://api.telegram.org/bot" + "7123456789" + ":AA" + "p6" * 16 + "P" + "/getUpdates",
    "A=1" + BACKSLASH + "n" + "sk-" + "ant-api03-" + "q7" * 12,
    "MTE" + "r8" * 11 + "R" + "." + "Gs9s9s" + "." + "t1" * 14,
    "https://discord.com/api/webhooks/" + "1234567890123456789" + "/" + "u2" * 34,
    "xapp-1-" + "A0" + "B1" * 10 + "-" + "c3" * 30,
    "https://hooks.slack.com/services/" + "T01ABCDEF/B01ABCDEF/" + "v4" * 12,
    "syt_" + "YWxpY2U" + "_" + "w5" * 10 + "_" + "x6y7z8",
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
    f"the project's placeholders: <ROOT>{HOME}x, <Version>{HOME}config.yaml, <v>{HOME}state.db",
    f'a sandbox in shell: mkdir -p "$SANDBOX"{HOME}alice/.hermes; cp x $(mktemp -d){HOME}alice',
    f"font and document files: inter{AT}4.woff2, logo{AT}2x.avif, spec{AT}v2.pdf",
    "-----BEGIN " + "PUBLIC KEY-----",
    "words, not keys: sk-learn-and-more-words-like-it, task-1234567890abcdefghijk",
]


def environment(
    repo: Path, author: str = NO_REPLY, locale: str = "", extra: dict[str, str] | None = None
) -> dict[str, str]:
    """No global or system git configuration, and a throwaway author."""
    return {
        **({"LC_ALL": locale} if locale else {}),
        "PATH": "/usr/bin:/bin",
        "HOME": str(repo),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "someone",
        "GIT_AUTHOR_EMAIL": author,
        "GIT_COMMITTER_NAME": "someone",
        "GIT_COMMITTER_EMAIL": NO_REPLY,
        **(extra or {}),
    }


def git(
    repo: Path,
    *args: str,
    author: str = NO_REPLY,
    locale: str = "",
    extra: dict[str, str] | None = None,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run git in `repo` in `environment`.

    Past `timeout` seconds, git and every process it started are killed, and the test fails.
    """
    with subprocess.Popen(
        ["git", "-C", str(repo), *args],
        env=environment(repo, author, locale, extra),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        start_new_session=True,
    ) as process:
        try:
            out, err = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            raise
    return subprocess.CompletedProcess(process.args, process.returncode, out, err)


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
    repo: Path,
    author: str = NO_REPLY,
    locale: str = "",
    extra: dict[str, str] | None = None,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the check from the root of `repo`, as the hook does."""
    run_check = "alias.privacy=!sh " + str(CHECK)
    return git(
        repo, "-c", run_check, "privacy", author=author, locale=locale, extra=extra, timeout=timeout
    )


def findings(result: subprocess.CompletedProcess[str]) -> list[str]:
    """The lines of a refusal that name a file and a line."""
    return [line for line in result.stderr.splitlines() if re.match(r".+:[0-9]+: ", line)]


@pytest.mark.slow
@pytest.mark.parametrize(("added", "what"), REFUSED)
def test_an_added_line_with_personal_or_hidden_data_is_refused_with_file_and_line(
    repo: Path, added: str, what: str
) -> None:
    stage(repo, "docs/notes.md", f"a first line\na second line\n{added}\n")

    result = check(repo)

    assert result.returncode == 1
    assert f"docs/notes.md:3: {what}" in result.stderr.splitlines()
    assert result.stderr.splitlines()[-1].startswith(RULE)


@pytest.mark.slow
@pytest.mark.parametrize("token", TOKENS)
def test_an_added_key_or_token_is_refused(repo: Path, token: str) -> None:
    stage(repo, "config.md", f"token = {token}\n")

    result = check(repo)

    assert result.returncode == 1
    assert "config.md:1: a key or token" in result.stderr.splitlines()


@pytest.mark.slow
def test_a_token_at_the_start_of_a_line_is_refused(repo: Path) -> None:
    stage(repo, "config.md", "ghp_" + "a1" * 18 + "\n")

    result = check(repo)

    assert findings(result) == ["config.md:1: a key or token"]


@pytest.mark.slow
@pytest.mark.parametrize("code", BIDI, ids=[f"U+{code:04X}" for code in BIDI])
def test_an_added_raw_bidi_control_character_is_refused(repo: Path, code: int) -> None:
    stage(repo, "app.py", f"print('safe')  # {chr(code)} a comment\n")

    result = check(repo)

    assert result.returncode == 1
    assert "app.py:1: a raw bidi control character" in result.stderr.splitlines()


@pytest.mark.slow
@pytest.mark.parametrize("added", PASSING)
def test_placeholders_made_up_values_and_escapes_pass(repo: Path, added: str) -> None:
    stage(repo, "docs/notes.md", f"{added}\n")

    result = check(repo)

    assert result.returncode == 0, result.stderr


@pytest.mark.slow
def test_only_the_lines_a_commit_adds_are_checked(repo: Path) -> None:
    # old.md already holds a home path; a commit that adds a clean line to it passes.
    stage(repo, "old.md", f"an old line with {HOME}alice/notes in it\na new clean line\n")

    result = check(repo)

    assert result.returncode == 0, result.stderr


@pytest.mark.slow
def test_a_renamed_file_keeps_its_old_lines_unchecked(repo: Path) -> None:
    configure(repo, {"diff.renames": "false"})
    assert git(repo, "mv", "old.md", "moved.md").returncode == 0

    result = check(repo)

    assert result.returncode == 0, result.stderr


@pytest.mark.slow
def test_a_deleted_file_adds_no_lines(repo: Path) -> None:
    assert git(repo, "rm", "-q", "old.md").returncode == 0

    result = check(repo)

    assert result.returncode == 0, result.stderr


@pytest.mark.slow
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


@pytest.mark.slow
def test_git_diff_opts_in_the_environment_change_no_line_number(repo: Path) -> None:
    old = f"an old line with {HOME}alice/notes in it"
    stage(repo, "old.md", f"a new first line\n{old}\n{HOME}zed/x\n")

    result = check(repo, extra={"GIT_DIFF_OPTS": "--unified=3"})

    assert findings(result) == [f"old.md:3: a home path, {HOME}zed"]


@pytest.mark.slow
@pytest.mark.parametrize(
    "line",
    [
        "0123456789abcdef" * 12_500 + f" git{AT}github.com {HOME}zed/x",
        "abcdefghij." * 18_000 + f" {HOME}zed/x",
    ],
    ids=["hex and an address", "dotted"],
)
def test_a_long_line_is_read_in_linear_time(repo: Path, line: str) -> None:
    # A bound, not a measured time: the quadratic reading took minutes here.
    stage(repo, "blob.md", line + "\n")

    result = check(repo, timeout=60)

    assert findings(result) == [f"blob.md:1: a home path, {HOME}zed"]


@pytest.mark.slow
@pytest.mark.parametrize("attribute", ["-diff", "binary"])
def test_a_text_file_an_attribute_marks_binary_is_still_read(repo: Path, attribute: str) -> None:
    (repo / ".git" / "info").mkdir(exist_ok=True)
    (repo / ".git" / "info" / "attributes").write_text(f"*.md {attribute}\n", encoding="utf-8")
    stage(repo, "notes.md", f"a line\n{HOME}zed/x\n")

    result = check(repo)

    assert findings(result) == [f"notes.md:2: a home path, {HOME}zed"]


@pytest.mark.slow
def test_a_text_file_over_the_size_threshold_is_still_read(repo: Path) -> None:
    configure(repo, {"core.bigFileThreshold": "1k"})
    stage(repo, "big.md", "x" * 2048 + f"\n{HOME}zed/x\n")

    result = check(repo)

    assert findings(result) == [f"big.md:2: a home path, {HOME}zed"]


@pytest.mark.slow
def test_a_binary_file_is_not_read_as_text(repo: Path) -> None:
    # A NUL byte makes the file binary: byte runs in it that spell a BOM, a bidi character or a
    # home path are no text.
    raw = BOM + chr(0x202E) + f" {HOME}zed/x\n"
    stage(repo, "image.png", b"\x89PNG\r\n\x00\x00" + raw.encode())

    result = check(repo)

    assert result.returncode == 0, result.stderr


@pytest.mark.slow
def test_a_staged_file_git_cannot_read_stops_the_check(repo: Path) -> None:
    stage(repo, "notes.md", "a clean line\n")
    blob = git(repo, "rev-parse", ":notes.md").stdout.strip()
    (repo / ".git" / "objects" / blob[:2] / blob[2:]).unlink()
    (repo / "notes.md").unlink()  # else git reads the unchanged file instead of the blob

    result = check(repo)

    assert result.returncode == 2


@pytest.mark.slow
def test_a_git_that_lacks_an_option_of_the_check_stops_it(repo: Path, tmp_path: Path) -> None:
    stage(repo, "notes.md", f"{HOME}zed/x\n")
    real = shutil.which("git", path="/usr/bin:/bin")
    shim = tmp_path / "bin"
    shim.mkdir()
    (shim / "git").write_text(
        '#!/bin/sh\ncase " $* " in *" --inter-hunk-context=0 "*) exit 129 ;; esac\n'
        f'exec {real} "$@"\n',
        encoding="utf-8",
    )
    (shim / "git").chmod(0o755)

    # Run as a hook runs it: through a git alias, git would put its own directory first on PATH.
    result = subprocess.run(
        ["sh", str(CHECK)],
        cwd=repo,
        env=environment(repo, extra={"PATH": f"{shim}:/usr/bin:/bin"}),
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 2


@pytest.mark.slow
def test_every_finding_is_named_in_order(repo: Path) -> None:
    stage(repo, "a.md", f"{HOME}zed/x\n")
    stage(repo, "b.md", f"a clean line\n{MAIL}\n")

    result = check(repo)

    assert findings(result) == [
        f"a.md:1: a home path, {HOME}zed",
        f"b.md:2: an e-mail address, {MAIL}",
    ]


@pytest.mark.slow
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


@pytest.mark.slow
def test_a_file_name_with_a_space_is_named_whole(repo: Path) -> None:
    stage(repo, "my notes.md", f"{HOME}zed/x\n")

    result = check(repo)

    assert findings(result) == [f"my notes.md:1: a home path, {HOME}zed"]


@pytest.mark.slow
def test_a_file_name_with_other_letters_is_named_as_it_is(repo: Path) -> None:
    name = "caf" + chr(0xE9) + ".md"
    stage(repo, name, f"{HOME}zed/x\n")

    result = check(repo)

    assert findings(result) == [f"{name}:1: a home path, {HOME}zed"]


@pytest.mark.slow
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


@pytest.mark.slow
def test_an_added_line_that_looks_like_a_file_header_is_read_as_a_line(repo: Path) -> None:
    # In the diff, the second line reads "+++ b/evil.md", like the header of another file.
    stage(repo, "a.md", f"x\n++ b/evil.md\n{HOME}zed/x\n")

    result = check(repo)

    assert findings(result) == [f"a.md:3: a home path, {HOME}zed"]


@pytest.mark.slow
def test_a_line_that_is_not_utf8_is_still_read(repo: Path) -> None:
    stage(repo, "notes.md", b"caf\xe9 " + f"{HOME}zed/x\n".encode())

    result = check(repo, locale="C.UTF-8")

    assert findings(result) == [f"notes.md:1: a home path, {HOME}zed"]


@pytest.mark.slow
def test_an_author_e_mail_that_is_not_a_no_reply_address_is_refused(repo: Path) -> None:
    stage(repo, "notes.md", "a clean line\n")

    result = check(repo, author="someone" + AT + "example.net")

    assert result.returncode == 1
    assert (
        f"the author e-mail <someone{AT}example.net> is not a GitHub no-reply address"
        in result.stderr
    )
    assert result.stderr.splitlines()[-1].startswith(RULE)


@pytest.mark.slow
@pytest.mark.parametrize("email", FORGED_NO_REPLY, ids=["address-at-domain", "address-then-one"])
def test_an_author_e_mail_that_only_ends_like_a_no_reply_address_is_refused(
    repo: Path, email: str
) -> None:
    stage(repo, "notes.md", "a clean line\n")

    result = check(repo, author=email)

    assert result.returncode == 1
    assert f"the author e-mail <{email}> is not a GitHub no-reply address" in result.stderr


@pytest.mark.slow
@pytest.mark.parametrize("email", GENUINE_NO_REPLY, ids=["id-and-login", "login", "hyphen", "bot"])
def test_each_form_of_no_reply_address_that_github_writes_passes(repo: Path, email: str) -> None:
    stage(repo, "notes.md", "a clean line\n")

    result = check(repo, author=email)

    assert result.returncode == 0, result.stderr


@pytest.mark.slow
def test_a_refusal_prints_no_control_characters(repo: Path) -> None:
    stage(repo, "notes.md", "a clean line\n")

    result = check(repo, author="x" + chr(27) + "[2J" + AT + "example.net")

    assert result.returncode == 1
    assert chr(27) not in result.stderr


@pytest.mark.slow
def test_the_check_takes_no_arguments() -> None:
    result = subprocess.run(
        ["sh", str(CHECK), "extra"], cwd=REPO, capture_output=True, text=True, check=False
    )

    assert result.returncode == 2
    assert result.stderr.startswith("usage: sh scripts/privacy-check.sh")


def commit_staged(
    repo: Path, message: str, author: str = NO_REPLY, committer: str = NO_REPLY
) -> str:
    """Commit what is staged, with no hook, as `author` and `committer`; the commit's id."""
    made = git(
        repo,
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        message,
        author=author,
        extra={"GIT_COMMITTER_EMAIL": committer},
    )
    assert made.returncode == 0, made.stderr
    return git(repo, "rev-parse", "HEAD").stdout.strip()


def check_commit(repo: Path, commit_id: str) -> subprocess.CompletedProcess[str]:
    """Check a stored commit from the root of `repo`, as CI and the push hook do (R-064)."""
    run_check = "alias.privacy=!sh " + str(CHECK)
    return git(repo, "-c", run_check, "privacy", "--commit", commit_id)


@pytest.mark.slow
def test_a_stored_commit_is_checked_by_its_own_lines(repo: Path) -> None:
    stage(repo, "notes.md", f"a line\nsee {HOME}zed/x\n")
    bad = commit_staged(repo, "docs(01.7.1): a home path")
    stage(repo, "clean.md", "a clean line\n")
    good = commit_staged(repo, "docs(01.7.1): a clean line")

    refused = check_commit(repo, bad)

    assert refused.returncode == 1
    assert findings(refused) == [f"notes.md:2: a home path, {HOME}zed"]
    short = git(repo, "rev-parse", "--short", bad).stdout.strip()
    assert f"commit {short} fails the privacy check, for the reasons above" in refused.stderr
    assert check_commit(repo, good).returncode == 0


@pytest.mark.slow
def test_a_stored_root_commit_is_checked_against_nothing(repo: Path) -> None:
    root = git(repo, "rev-list", "--max-parents=0", "HEAD").stdout.strip()

    result = check_commit(repo, root)

    assert findings(result) == [f"old.md:1: a home path, {HOME}alice"]


@pytest.mark.slow
def test_a_stored_commit_message_is_checked(repo: Path) -> None:
    sha = commit_staged(repo, f"docs(01.7.1): a note\n\nThe run failed in {HOME}zed/src.")
    short = git(repo, "rev-parse", "--short", sha).stdout.strip()

    result = check_commit(repo, sha)

    assert findings(result) == [f"commit {short} message:3: a home path, {HOME}zed"]


@pytest.mark.slow
@pytest.mark.parametrize(
    ("author", "committer", "refusal"),
    [
        (NO_REPLY, NO_REPLY, ""),
        (NO_REPLY, "noreply" + AT + "github.com", ""),
        ("someone" + AT + "example.net", NO_REPLY, "the author e-mail <someone" + AT),
        (NO_REPLY, "someone" + AT + "example.net", "the committer e-mail <someone" + AT),
    ],
    ids=["no-reply", "github-committer", "author", "committer"],
)
def test_a_stored_commit_needs_no_reply_e_mails(
    repo: Path, author: str, committer: str, refusal: str
) -> None:
    sha = commit_staged(repo, "docs(01.7.1): who made it", author=author, committer=committer)

    result = check_commit(repo, sha)

    if refusal:
        short = git(repo, "rev-parse", "--short", sha).stdout.strip()
        assert result.returncode == 1
        assert f"{refusal}example.net> of commit {short} is not a GitHub no-reply address" in (
            result.stderr
        )
    else:
        assert result.returncode == 0, result.stderr


@pytest.mark.slow
@pytest.mark.parametrize("who", ["author", "committer"])
def test_a_stored_commit_whose_e_mail_only_ends_like_a_no_reply_address_is_refused(
    repo: Path, who: str
) -> None:
    forged = FORGED_NO_REPLY[0]
    sha = commit_staged(repo, "docs(01.7.1): who made it", **{who: forged})
    short = git(repo, "rev-parse", "--short", sha).stdout.strip()

    result = check_commit(repo, sha)

    assert result.returncode == 1
    assert f"the {who} e-mail <{forged}> of commit {short} is not a GitHub no-reply" in (
        result.stderr
    )


@pytest.mark.slow
def test_a_stored_merge_leaves_its_lines_to_the_commits_it_merges(repo: Path) -> None:
    assert git(repo, "checkout", "-q", "-b", "side").returncode == 0
    stage(repo, "side.md", f"see {HOME}zed/x\n")
    side = commit_staged(repo, "docs(01.7.1): on the side")
    assert git(repo, "checkout", "-q", "-").returncode == 0
    stage(repo, "trunk.md", "a clean line\n")
    commit_staged(repo, "docs(01.7.1): on the trunk")
    assert git(repo, "merge", "-q", "--no-ff", "--no-edit", "side").returncode == 0
    merge = git(repo, "rev-parse", "HEAD").stdout.strip()

    assert check_commit(repo, side).returncode == 1
    assert check_commit(repo, merge).returncode == 0


@pytest.mark.slow
def test_a_stored_merge_is_checked_for_the_lines_it_adds_itself(repo: Path) -> None:
    assert git(repo, "checkout", "-q", "-b", "side").returncode == 0
    stage(repo, "side.md", "a clean line\n")
    commit_staged(repo, "docs(01.7.1): on the side")
    assert git(repo, "checkout", "-q", "-").returncode == 0
    stage(repo, "trunk.md", "a clean line\n")
    commit_staged(repo, "docs(01.7.1): on the trunk")
    assert git(repo, "merge", "-q", "--no-ff", "--no-commit", "side").returncode == 0
    stage(repo, "trunk.md", f"a clean line\nsee {HOME}zed/x\n")
    merge = commit_staged(repo, "Merge branch 'side'")

    result = check_commit(repo, merge)

    assert findings(result) == [f"trunk.md:2: a home path, {HOME}zed"]


@pytest.mark.slow
def test_a_stored_commit_is_read_as_stored_whatever_replaces_it_here(repo: Path) -> None:
    stage(repo, "notes.md", f"see {HOME}zed/x\n")
    stored = commit_staged(repo, "docs(01.7.1): a home path")
    assert git(repo, "reset", "-q", "--hard", "HEAD~1").returncode == 0
    stage(repo, "notes.md", "a clean line\n")
    clean = commit_staged(repo, "docs(01.7.1): a clean line")
    assert git(repo, "replace", stored, clean).returncode == 0

    result = check_commit(repo, stored)

    assert findings(result) == [f"notes.md:1: a home path, {HOME}zed"]


@pytest.mark.slow
def test_a_stored_text_file_an_attribute_marks_binary_is_still_read(repo: Path) -> None:
    (repo / ".git" / "info").mkdir(exist_ok=True)
    (repo / ".git" / "info" / "attributes").write_text("*.md -diff\n", encoding="utf-8")
    stage(repo, "notes.md", f"a line\n{HOME}zed/x\n")
    sha = commit_staged(repo, "docs(01.7.1): marked binary")
    # Neither the index nor the working tree holds it any more: the check reads the commit.
    assert git(repo, "rm", "-q", "notes.md").returncode == 0

    result = check_commit(repo, sha)

    assert findings(result) == [f"notes.md:2: a home path, {HOME}zed"]


@pytest.mark.slow
def test_the_stored_mode_needs_a_commit(repo: Path) -> None:
    result = check_commit(repo, "0" * 40)

    assert result.returncode == 2
    assert result.stderr.startswith("usage: sh scripts/privacy-check.sh")


@pytest.fixture
def hooked(repo: Path, tmp_path: Path) -> Path:
    """`repo` with the check and its hooks, run as Husky's wrappers run them."""
    (repo / "scripts").mkdir()
    shutil.copy(CHECK, repo / "scripts" / "privacy-check.sh")
    shutil.copy(REPO / "scripts" / "staged-checks.sh", repo / "scripts" / "staged-checks.sh")
    (repo / ".husky").mkdir()
    shutil.copy(HOOK, repo / ".husky" / "pre-commit")
    shutil.copy(MERGE_HOOK, repo / ".husky" / "pre-merge-commit")
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    for name in ("pre-commit", "pre-merge-commit"):
        (hooks / name).write_text(f"#!/bin/sh\nexec sh .husky/{name}\n", encoding="utf-8")
        (hooks / name).chmod(0o755)
    assert git(repo, "config", "core.hooksPath", str(hooks)).returncode == 0
    return repo


@pytest.mark.slow
def test_the_hook_refuses_a_commit_that_adds_a_home_path_with_a_made_up_user_name(
    hooked: Path,
) -> None:
    stage(hooked, "notes.md", f"a line\nsee {HOME}zed/notes.txt\n")

    result = git(hooked, "commit", "-q", "-m", "docs(01.3.2): a home path")

    assert result.returncode != 0
    assert f"notes.md:2: a home path, {HOME}zed" in result.stderr.splitlines()
    subject = git(hooked, "log", "-1", "--format=%s").stdout.strip()
    assert subject == "docs(01.3.2): the first commit"


@pytest.mark.slow
def test_the_hook_lets_a_clean_commit_through(hooked: Path) -> None:
    stage(hooked, "notes.md", "a clean line\n")

    result = git(hooked, "commit", "-q", "-m", "docs(01.3.2): a clean line")

    assert result.returncode == 0, result.stderr


@pytest.mark.slow
def test_the_hook_checks_only_what_a_partial_commit_takes(hooked: Path) -> None:
    stage(hooked, "dirty.md", f"{HOME}zed/x\n")
    stage(hooked, "clean.md", "a clean line\n")

    result = git(hooked, "commit", "-q", "-m", "docs(01.3.2): the clean file", "--", "clean.md")

    assert result.returncode == 0, result.stderr
    assert git(hooked, "log", "-1", "--format=%s").stdout.strip() == "docs(01.3.2): the clean file"


@pytest.mark.slow
def test_a_merge_that_brings_a_home_path_is_refused(hooked: Path) -> None:
    assert git(hooked, "checkout", "-q", "-b", "side").returncode == 0
    stage(hooked, "side.md", f"see {HOME}zed/x\n")
    # A commit made where no hook ran, as in a worktree before pnpm install.
    made = git(hooked, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "docs(01.3.2): x")
    assert made.returncode == 0, made.stderr
    assert git(hooked, "checkout", "-q", "-").returncode == 0
    stage(hooked, "trunk.md", "a clean line\n")
    assert git(hooked, "commit", "-q", "-m", "docs(01.3.2): on the trunk").returncode == 0

    result = git(hooked, "merge", "--no-edit", "side")

    assert result.returncode != 0
    assert f"side.md:1: a home path, {HOME}zed" in result.stderr.splitlines()


@pytest.mark.parametrize(
    ("hook", "text"),
    [
        (HOOK, "sh scripts/privacy-check.sh && sh scripts/staged-checks.sh\n"),
        (MERGE_HOOK, "sh scripts/privacy-check.sh\n"),
    ],
    ids=["pre-commit", "pre-merge-commit"],
)
def test_the_hooks_run_the_check_first(hook: Path, text: str) -> None:
    # Then the staged checks of 01.3.3, only once the check passed, however the hook is run.
    assert hook.read_text(encoding="utf-8") == text


@pytest.mark.slow
def test_git_ignores_the_coverage_files_of_an_interrupted_test_run() -> None:
    # Coverage names them after the machine, and they hold the path of the repository. The check
    # reads neither a file's name nor binary content.
    left = ".coverage.some-machine.pid4242.XabcdefX.HabcdefH"

    found = subprocess.run(
        ["git", "-C", str(REPO), "check-ignore", "--verbose", left],
        capture_output=True,
        text=True,
        check=False,
    )

    assert found.stdout.startswith(".gitignore:"), "a commit of every file would publish it"


@pytest.mark.slow
@pytest.mark.parametrize(
    "script", [CHECK, HOOK, MERGE_HOOK], ids=["check", "pre-commit", "pre-merge-commit"]
)
def test_the_check_and_the_hook_pass_shellcheck(script: Path) -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"

    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(script)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
