"""hvm's marked block in shell startup files: appended once, replaced in place, removed exactly.

Expected texts are written out by hand. The marker lines are spelled out literally rather than
imported: blocks written by earlier hvm versions must keep being found and removed.
"""

from __future__ import annotations

import pytest

from hvm.core.rcfile import apply, encoding_problem, has_block, remove

BODY = ("export A=1", "export B=2")
OTHER_BODY = ("export OLD=1",)

LF_BLOCK = "# >>> hvm (Hermes version manager) >>>\nexport A=1\nexport B=2\n# <<< hvm <<<\n"
CRLF_BLOCK = (
    "# >>> hvm (Hermes version manager) >>>\r\nexport A=1\r\nexport B=2\r\n# <<< hvm <<<\r\n"
)
LF_BLOCK_NEWLINE_ADDED = (
    "# >>> hvm (Hermes version manager) >>> (newline added)\n"
    "export A=1\nexport B=2\n# <<< hvm <<<\n"
)
CRLF_BLOCK_NEWLINE_ADDED = (
    "# >>> hvm (Hermes version manager) >>> (newline added)\r\n"
    "export A=1\r\nexport B=2\r\n# <<< hvm <<<\r\n"
)
OLD_BLOCK = "# >>> hvm (Hermes version manager) >>>\nexport OLD=1\n# <<< hvm <<<\n"
OLD_BLOCK_CRLF = "# >>> hvm (Hermes version manager) >>>\r\nexport OLD=1\r\n# <<< hvm <<<\r\n"
OLD_BLOCK_NEWLINE_ADDED = (
    "# >>> hvm (Hermes version manager) >>> (newline added)\nexport OLD=1\n# <<< hvm <<<\n"
)

# Texts that hold no complete block, including near misses that must stay untouched.
TEXTS_WITHOUT_A_BLOCK = [
    pytest.param("", id="empty"),
    pytest.param("alias ll='ls -l'\n", id="lf"),
    pytest.param("alias ll='ls -l'", id="no-final-newline"),
    pytest.param("a\r\nb\r\n", id="crlf"),
    pytest.param("a\r\nb", id="crlf-no-final-newline"),
    pytest.param("a\r", id="lone-cr"),
    pytest.param("\n\n", id="blank-lines"),
    pytest.param("\N{BYTE ORDER MARK}# profile\r\n", id="byte-order-mark"),
    pytest.param("echo 'héllo ✓'\x0c\N{LINE SEPARATOR}", id="unicode-and-python-only-breaks"),
    pytest.param("# >>> hvm (Hermes version manager) >>>\nmine\n", id="begin-marker-never-closed"),
    pytest.param("mine\n# <<< hvm <<<", id="stray-end-marker"),
    pytest.param(
        'echo "# >>> hvm (Hermes version manager) >>>"\nx\necho "# <<< hvm <<<"\n',
        id="markers-inside-other-lines",
    ),
]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("", LF_BLOCK, id="empty"),
        pytest.param("alias ll='ls -l'\n", "alias ll='ls -l'\n" + LF_BLOCK, id="lf"),
        pytest.param("a\r\nb\r\n", "a\r\nb\r\n" + LF_BLOCK, id="crlf"),
        pytest.param("a\r\nb\nc\n", "a\r\nb\nc\n" + LF_BLOCK, id="mostly-lf"),
        pytest.param("a\nb\r\nc\r\n", "a\nb\r\nc\r\n" + LF_BLOCK, id="mostly-crlf"),
    ],
)
def test_apply_appends_a_block_with_lf_line_endings_whatever_the_text_uses(
    text: str, expected: str
) -> None:
    """A POSIX shell, fish and elvish would take the CR of a CRLF ending for part of a line."""
    assert apply(text, BODY) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("", LF_BLOCK, id="empty"),
        pytest.param("a\r\nb\r\n", "a\r\nb\r\n" + CRLF_BLOCK, id="crlf"),
        pytest.param("a\r\nb\nc\n", "a\r\nb\nc\n" + LF_BLOCK, id="mostly-lf"),
        pytest.param("a\nb\r\nc\r\n", "a\nb\r\nc\r\n" + CRLF_BLOCK, id="mostly-crlf"),
    ],
)
def test_for_a_shell_that_reads_crlf_the_block_takes_the_line_endings_of_most_lines(
    text: str, expected: str
) -> None:
    assert apply(text, BODY, crlf=True) == expected


@pytest.mark.parametrize(
    ("text", "crlf", "expected"),
    [
        pytest.param(
            "alias ll='ls -l'", False, "alias ll='ls -l'\n" + LF_BLOCK_NEWLINE_ADDED, id="lf"
        ),
        pytest.param("a\r\nb", False, "a\r\nb\n" + LF_BLOCK_NEWLINE_ADDED, id="crlf-text"),
        pytest.param(
            "a\r\nb", True, "a\r\nb\r\n" + CRLF_BLOCK_NEWLINE_ADDED, id="crlf-text-crlf-shell"
        ),
        pytest.param("a\r", False, "a\r\n" + LF_BLOCK_NEWLINE_ADDED, id="lone-cr"),
        # Line breaks for Python's splitlines, not for a shell: the last line is still open.
        pytest.param("clear\x0c", False, "clear\x0c\n" + LF_BLOCK_NEWLINE_ADDED, id="form-feed"),
        pytest.param(
            "ls\N{LINE SEPARATOR}",
            False,
            "ls\N{LINE SEPARATOR}\n" + LF_BLOCK_NEWLINE_ADDED,
            id="line-separator",
        ),
    ],
)
def test_apply_ends_an_open_last_line_and_records_that_in_the_begin_line(
    text: str, crlf: bool, expected: str
) -> None:
    assert apply(text, BODY, crlf=crlf) == expected


@pytest.mark.parametrize(
    ("text", "crlf", "expected"),
    [
        pytest.param(
            "before\n" + OLD_BLOCK + "after\n", False, "before\n" + LF_BLOCK + "after\n", id="lf"
        ),
        pytest.param(
            "before\r\n" + OLD_BLOCK_CRLF + "after\r\n",
            False,
            "before\r\n" + LF_BLOCK + "after\r\n",
            id="crlf-block-gets-lf",
        ),
        pytest.param(
            "before\r\n" + OLD_BLOCK_CRLF + "after\r\n",
            True,
            "before\r\n" + CRLF_BLOCK + "after\r\n",
            id="crlf-block-kept-for-a-crlf-shell",
        ),
        pytest.param(
            "abc\n" + OLD_BLOCK_NEWLINE_ADDED,
            False,
            "abc\n" + LF_BLOCK_NEWLINE_ADDED,
            id="newline-added",
        ),
        pytest.param(
            "a\r\nb\r\n" + OLD_BLOCK_CRLF.replace(">>>\r\n", ">>> (newline added)\r\n", 1),
            False,
            "a\r\nb\n" + LF_BLOCK_NEWLINE_ADDED,
            id="added-crlf-newline-becomes-lf-with-the-block",
        ),
        pytest.param(
            "a\n" + OLD_BLOCK.removesuffix("\n"),
            False,
            "a\n" + LF_BLOCK,
            id="block-without-final-newline",
        ),
        pytest.param(
            "a\n" + OLD_BLOCK + "b\n" + OLD_BLOCK + "c\n",
            False,
            "a\n" + LF_BLOCK + "b\nc\n",
            id="later-copies-dropped",
        ),
        pytest.param(
            "a\r\nb\r\nc\r\nd\r\ne\r\n" + OLD_BLOCK,
            True,
            "a\r\nb\r\nc\r\nd\r\ne\r\n" + LF_BLOCK,
            id="block-keeps-its-line-endings-for-a-crlf-shell",
        ),
    ],
)
def test_apply_replaces_an_existing_block_in_place(text: str, crlf: bool, expected: str) -> None:
    assert apply(text, BODY, crlf=crlf) == expected


def test_a_crlf_block_turned_lf_is_still_taken_back_byte_for_byte() -> None:
    """The line ending added before a CRLF block becomes LF with it, so remove takes it back."""
    original = "a\r\nb"
    written_for_a_crlf_shell = apply(original, BODY, crlf=True)

    assert remove(apply(written_for_a_crlf_shell, BODY)) == original


CRLF_SETTINGS = pytest.mark.parametrize("crlf", [False, True], ids=["lf-shell", "crlf-shell"])


@CRLF_SETTINGS
@pytest.mark.parametrize("text", TEXTS_WITHOUT_A_BLOCK)
def test_remove_takes_back_apply_byte_for_byte(text: str, crlf: bool) -> None:
    assert remove(apply(text, BODY, crlf=crlf)) == text


@CRLF_SETTINGS
@pytest.mark.parametrize("text", TEXTS_WITHOUT_A_BLOCK)
def test_applying_again_gives_the_same_text_as_applying_once(text: str, crlf: bool) -> None:
    assert apply(apply(text, OTHER_BODY, crlf=crlf), BODY, crlf=crlf) == apply(
        text, BODY, crlf=crlf
    )


@CRLF_SETTINGS
@pytest.mark.parametrize("text", TEXTS_WITHOUT_A_BLOCK)
def test_has_block_sees_the_block_apply_wrote_and_nothing_else(text: str, crlf: bool) -> None:
    assert not has_block(text)
    assert has_block(apply(text, BODY, crlf=crlf))


def read_as_hvm_does(data: bytes) -> str:
    """A file's bytes as setup reads them: UTF-8, other bytes kept as surrogate escapes."""
    return data.decode("utf-8", "surrogateescape")


@pytest.mark.parametrize(
    ("data", "problem"),
    [
        pytest.param(
            "\N{BYTE ORDER MARK}Set-Alias ll ls\r\n".encode("utf-16-le"),
            "it is UTF-16LE text",
            id="utf-16le",
        ),
        pytest.param(
            "\N{BYTE ORDER MARK}Set-Alias ll ls\r\n".encode("utf-16-be"),
            "it is UTF-16BE text",
            id="utf-16be",
        ),
        pytest.param(
            "\N{BYTE ORDER MARK}set x 1\n".encode("utf-32-le"), "it is UTF-32LE text", id="utf-32le"
        ),
        pytest.param(
            "\N{BYTE ORDER MARK}set x 1\n".encode("utf-32-be"), "it is UTF-32BE text", id="utf-32be"
        ),
        pytest.param(
            "Set-Alias ll ls\r\n".encode("utf-16-le"),
            "it holds NUL bytes, as UTF-16 and UTF-32 text do",
            id="utf-16-without-byte-order-mark",
        ),
        pytest.param(
            b"export A=1\n\x00", "it holds NUL bytes, as UTF-16 and UTF-32 text do", id="nul"
        ),
    ],
)
def test_encoding_problem_names_the_encoding_of_text_hvm_cannot_add_utf8_lines_to(
    data: bytes, problem: str
) -> None:
    assert encoding_problem(read_as_hvm_does(data)) == problem


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b"", id="empty"),
        pytest.param(b"export A=1\r\n", id="ascii"),
        pytest.param(
            "\N{BYTE ORDER MARK}echo 'héllo ✓'\n".encode(), id="utf-8-with-byte-order-mark"
        ),
        pytest.param(b"echo caf\xe9\n", id="latin-1-bytes"),  # shells read bytes, hvm keeps them
    ],
)
def test_encoding_problem_accepts_text_a_shell_reads_byte_by_byte(data: bytes) -> None:
    assert encoding_problem(read_as_hvm_does(data)) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("a\n" + OLD_BLOCK + "z\n", "a\nz\n", id="text-after-the-block-kept"),
        pytest.param("a\n" + OLD_BLOCK.removesuffix("\n"), "a\n", id="block-without-final-newline"),
        pytest.param("a\n" + OLD_BLOCK + "b\n" + OLD_BLOCK, "a\nb\n", id="every-copy"),
        pytest.param(
            "abc\n" + OLD_BLOCK_NEWLINE_ADDED + "export X=1\n",
            "abc\nexport X=1\n",
            id="added-newline-kept-when-text-follows",
        ),
        pytest.param(
            "# >>> hvm (Hermes version manager) >>>\nmine\n" + OLD_BLOCK,
            "# >>> hvm (Hermes version manager) >>>\nmine\n",
            id="unclosed-begin-marker-is-not-a-block",
        ),
        pytest.param(
            OLD_BLOCK + "mine\n# <<< hvm <<<\n",
            "mine\n# <<< hvm <<<\n",
            id="stray-end-marker-below-a-block-is-not-part-of-it",
        ),
        # For a shell the form feed does not end the line, so this is one line of the user's.
        pytest.param("echo hi\x0c" + OLD_BLOCK, "echo hi\x0c" + OLD_BLOCK, id="marker-mid-line"),
        pytest.param("plain\n", "plain\n", id="nothing-to-remove"),
    ],
)
def test_remove_cuts_out_exactly_the_marked_lines(text: str, expected: str) -> None:
    assert remove(text) == expected
