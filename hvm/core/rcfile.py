"""hvm's marked block in shell startup files: add it, replace it in place, take it back exactly.

A block is a run of whole lines from a BEGIN marker line to the next END marker line. An END line
closes the nearest BEGIN line above it, so the text below an unclosed BEGIN marker is never taken
for part of a block. Lines end at LF only, as they do for every shell hvm writes to; a CR before
the LF belongs to the line ending when hvm reads a block, and hvm writes one only for a shell
that reads it so (PowerShell).

Callers read and write the files without newline translation (``newline=""``) and with
``errors="surrogateescape"``, so CRLF line endings and bytes that are not UTF-8 survive and
``remove`` restores a file byte for byte.
"""

from __future__ import annotations

import codecs
from collections.abc import Sequence
from dataclasses import dataclass

BEGIN = "# >>> hvm (Hermes version manager) >>>"
END = "# <<< hvm <<<"
_NEWLINE_ADDED = " (newline added)"
_BEGIN_LINES = (BEGIN, BEGIN + _NEWLINE_ADDED)
# UTF-32LE's starts with UTF-16LE's, so it comes first.
_WIDE_BYTE_ORDER_MARKS = (
    ("UTF-32LE", codecs.BOM_UTF32_LE),
    ("UTF-32BE", codecs.BOM_UTF32_BE),
    ("UTF-16LE", codecs.BOM_UTF16_LE),
    ("UTF-16BE", codecs.BOM_UTF16_BE),
)


@dataclass(frozen=True)
class _Block:
    """Lines ``start`` up to, but not including, ``stop`` hold a block."""

    start: int
    stop: int
    eol: str
    newline_added: bool


def apply(text: str, body: Sequence[str], *, crlf: bool = False) -> str:
    """Put hvm's block, holding ``body``, into a startup file's text.

    An existing block is replaced where it stands; later copies of the block are dropped.
    Otherwise the block is appended. Before appending to text whose last line is still open,
    the line is ended and the BEGIN line records that, so ``remove`` can take it back.

    The block's lines end with LF whatever the text's line endings: a POSIX shell, fish and
    elvish take the CR of a CRLF line ending for part of the line, which would put it into
    ``HVM_HOME`` and ``PATH``. For a shell that reads CRLF line endings (``crlf``), an appended
    block takes CRLF line endings when most of the text's line endings are CRLF, and a replaced
    one keeps its own.

    Args:
        text: The file's current content.
        body: The lines to put between the markers, without line endings.
        crlf: Whether the file's shell reads CRLF line endings
            (`hvm.core.shells.reads_crlf`).

    Returns:
        The new content. Applying the same body again returns it unchanged.
    """
    lines = _split_lines(text)
    blocks = _find_blocks(lines)
    if blocks:
        first = blocks[0]
        eol = first.eol if crlf else "\n"
        before = "".join(lines[: first.start])
        if first.newline_added and before.endswith(first.eol):
            # The line ending apply added goes with the block, so remove can take it back.
            before = before.removesuffix(first.eol) + eol
        after = remove("".join(lines[first.stop :]))
        return before + _render(body, eol, newline_added=first.newline_added) + after
    eol = _majority_line_ending(text) if crlf else "\n"
    newline_added = text != "" and not text.endswith("\n")
    return text + (eol if newline_added else "") + _render(body, eol, newline_added=newline_added)


def remove(text: str) -> str:
    """Take every hvm block out of a startup file's text.

    For any ``text`` without a block, ``remove(apply(text, body)) == text`` byte for byte. The
    line ending ``apply`` added before a block is taken back only while the block still ends
    the text, so a line written below the block is never joined to the line above it.

    Args:
        text: The file's current content.

    Returns:
        The content without hvm's blocks; text without a block comes back unchanged.
    """
    lines = _split_lines(text)
    kept: list[str] = []
    position = 0
    for block in _find_blocks(lines):
        kept += lines[position : block.start]
        ends_text = block.stop == len(lines)
        if block.newline_added and ends_text and kept and kept[-1].endswith(block.eol):
            kept[-1] = kept[-1].removesuffix(block.eol)
        position = block.stop
    kept += lines[position:]
    return "".join(kept)


def has_block(text: str) -> bool:
    """Whether a startup file's text holds an hvm block (a BEGIN line closed by an END line)."""
    return bool(_find_blocks(_split_lines(text)))


def encoding_problem(text: str) -> str | None:
    """Why hvm's UTF-8 block cannot go into a startup file's text, when the text is not UTF-8.

    A shell reads its startup file byte by byte, or by the file's byte order mark, so the block
    can go into any text but UTF-16 or UTF-32, where its bytes would be garbage. Such text starts
    with a byte order mark or, without one, holds NUL bytes, which no shell script holds.

    Args:
        text: The file's content, read with ``errors="surrogateescape"``.

    Returns:
        ``"it is <encoding> text"`` for text that starts with a UTF-16 or UTF-32 byte order
        mark (UTF-16LE, UTF-16BE, UTF-32LE or UTF-32BE), ``"it holds NUL bytes, as UTF-16 and
        UTF-32 text do"`` for other text with NUL bytes, else None.
    """
    data = text.encode("utf-8", "surrogateescape")
    for encoding, byte_order_mark in _WIDE_BYTE_ORDER_MARKS:
        if data.startswith(byte_order_mark):
            return f"it is {encoding} text"
    if b"\x00" in data:
        return "it holds NUL bytes, as UTF-16 and UTF-32 text do"
    return None


def _split_lines(text: str) -> list[str]:
    """``text`` cut after each LF; joining the pieces gives ``text`` back."""
    *complete, last = text.split("\n")
    return [line + "\n" for line in complete] + ([last] if last else [])


def _content(line: str) -> str:
    return line.removesuffix("\n").removesuffix("\r")


def _find_blocks(lines: Sequence[str]) -> list[_Block]:
    blocks: list[_Block] = []
    start: int | None = None
    for index, line in enumerate(lines):
        content = _content(line)
        if content in _BEGIN_LINES:
            start = index
        elif content == END and start is not None:
            begin_line = lines[start]
            blocks.append(
                _Block(
                    start=start,
                    stop=index + 1,
                    eol="\r\n" if begin_line.endswith("\r\n") else "\n",
                    newline_added=_content(begin_line) == BEGIN + _NEWLINE_ADDED,
                )
            )
            start = None
    return blocks


def _majority_line_ending(text: str) -> str:
    crlf = text.count("\r\n")
    return "\r\n" if crlf > text.count("\n") - crlf else "\n"


def _render(body: Sequence[str], eol: str, *, newline_added: bool) -> str:
    begin = BEGIN + _NEWLINE_ADDED if newline_added else BEGIN
    return "".join(line + eol for line in (begin, *body, END))
