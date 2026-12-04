"""User hooks for the version index, read from ``~/.hvm/hooks.json`` (written by the user).

The file holds one JSON object; every key is optional::

    {
      "hermes": {
        "remote": "<git remote to list versions from; default: the live checkout's origin>",
        "index": {"tag_pattern": "<regular expression a tag name must match in full>"},
        "latest": {"strategy": "highest" | "bin", "command": ["<program>", "<argument>", ...]}
      }
    }

Anything else in the file is an error, so that a misspelt key never goes unnoticed.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Final, Literal, cast

from hvm.core.errors import UsageError
from hvm.core.version import STABLE_TAG_RE

MAX_PATTERN_LENGTH: Final = 200


@dataclass(frozen=True)
class LatestRule:
    """How ``latest`` is chosen.

    Attributes:
        strategy: ``highest`` for the highest listed release, ``bin`` to ask ``command``.
        command: The program and its arguments for ``bin``.
    """

    strategy: Literal["highest", "bin"]
    command: tuple[str, ...] = ()


@dataclass(frozen=True)
class Hooks:
    """Where Hermes versions are listed from, which tags are versions, and what ``latest`` is.

    Attributes:
        remote: The git remote to list tags from; None for the live checkout's origin.
        tag_pattern: The pattern a tag name must match in full to count as a version.
        latest: How ``latest`` is chosen.
    """

    remote: str | None
    tag_pattern: re.Pattern[str]
    latest: LatestRule


DEFAULT_HOOKS: Final = Hooks(remote=None, tag_pattern=STABLE_TAG_RE, latest=LatestRule("highest"))


class _Invalid(Exception):
    """A key with an unusable value; ``parse`` turns it into a UsageError naming the file."""

    def __init__(self, key: str, problem: str) -> None:
        super().__init__(f"{key} {problem}")


def parse(text: str, source: str) -> Hooks:
    """Read hooks from the text of a hooks file; keys left out keep their defaults.

    Args:
        text: The file's text.
        source: Where the text comes from, shown at the start of error messages.

    Returns:
        The hooks.

    Raises:
        UsageError: for invalid JSON, an unknown key, a value of the wrong type, a remote that is
            empty or starts with ``-``, a tag pattern over 200 characters or that does not
            compile, or the ``bin`` strategy without a program. The message reads
            ``<source>: <key> <problem>``, e.g. ``<source>: hermes.latest.command must ...``.
    """
    try:
        data: object = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise UsageError(f"{source}: not valid JSON ({error})") from None
    try:
        return _hooks(data)
    except _Invalid as invalid:
        raise UsageError(f"{source}: {invalid}") from None


def _hooks(data: object) -> Hooks:
    root = _section(data, "", ("hermes",))
    hermes = _section(root.get("hermes", {}), "hermes", ("remote", "index", "latest"))
    index = _section(hermes.get("index", {}), "hermes.index", ("tag_pattern",))
    latest = _section(hermes.get("latest", {}), "hermes.latest", ("strategy", "command"))
    return Hooks(
        remote=_remote(hermes),
        tag_pattern=_tag_pattern(index),
        latest=_latest_rule(latest),
    )


def _section(value: object, key: str, known: tuple[str, ...]) -> dict[str, object]:
    """``value`` as a JSON object with only ``known`` keys; ``key`` is its path, "" at the top."""
    if not isinstance(value, dict):
        raise _Invalid(key or "the top level", "must be a JSON object")
    section = cast("dict[str, object]", value)
    for name in section:
        if name not in known:
            path = f"{key}.{name}" if key else name
            raise _Invalid(path, f"is not a known key (known: {', '.join(known)})")
    return section


def _remote(hermes: dict[str, object]) -> str | None:
    if "remote" not in hermes:
        return None
    remote = hermes["remote"]
    if not isinstance(remote, str) or not remote or remote.startswith("-"):
        raise _Invalid("hermes.remote", "must be a non-empty string that does not start with -")
    return remote


def _tag_pattern(index: dict[str, object]) -> re.Pattern[str]:
    if "tag_pattern" not in index:
        return DEFAULT_HOOKS.tag_pattern
    pattern = index["tag_pattern"]
    if not isinstance(pattern, str):
        raise _Invalid("hermes.index.tag_pattern", "must be a string")
    if len(pattern) > MAX_PATTERN_LENGTH:
        raise _Invalid(
            "hermes.index.tag_pattern", f"is longer than {MAX_PATTERN_LENGTH} characters"
        )
    try:
        return re.compile(pattern)
    except (re.error, OverflowError) as error:
        raise _Invalid("hermes.index.tag_pattern", f"does not compile: {error}") from None


def _latest_rule(latest: dict[str, object]) -> LatestRule:
    strategy = _strategy(latest.get("strategy", "highest"))
    command = _command(latest.get("command", []))
    if strategy == "bin" and not (command and command[0]):
        raise _Invalid(
            "hermes.latest.command", 'must name a program when hermes.latest.strategy is "bin"'
        )
    return LatestRule(strategy=strategy, command=command)


def _strategy(value: object) -> Literal["highest", "bin"]:
    if value == "highest":
        return "highest"
    if value == "bin":
        return "bin"
    raise _Invalid("hermes.latest.strategy", 'must be "highest" or "bin"')


def _command(value: object) -> tuple[str, ...]:
    if isinstance(value, list) and all(isinstance(argument, str) for argument in value):
        return tuple(cast("list[str]", value))
    raise _Invalid("hermes.latest.command", "must be a list of strings")
