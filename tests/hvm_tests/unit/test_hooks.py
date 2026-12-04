"""Tests for hvm.core.hooks: the user's hooks.json for the version index."""

from __future__ import annotations

import json

import pytest

from hvm.core.errors import ExitCode, UsageError
from hvm.core.hooks import DEFAULT_HOOKS, Hooks, LatestRule, parse

SOURCE = "/home/user/.hvm/hooks.json"


def hooks_json(hermes: object) -> str:
    return json.dumps({"hermes": hermes})


def test_default_hooks_list_strict_releases_from_the_live_origin() -> None:
    assert DEFAULT_HOOKS.remote is None
    assert DEFAULT_HOOKS.latest == LatestRule(strategy="highest", command=())
    for tag in ("v0.23.4", "v0.23.10", "v999.0.0"):
        assert DEFAULT_HOOKS.tag_pattern.fullmatch(tag), tag
    for name in ("v0.24.0-rc1", "v2026.7.20", "0.23.4", "v01.2.3", "main"):
        assert not DEFAULT_HOOKS.tag_pattern.fullmatch(name), name


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("{}", id="empty object"),
        pytest.param(hooks_json({}), id="empty hermes"),
        pytest.param(hooks_json({"index": {}, "latest": {}}), id="empty sections"),
        pytest.param(hooks_json({"latest": {"strategy": "highest"}}), id="explicit highest"),
    ],
)
def test_every_key_is_optional(text: str) -> None:
    assert parse(text, SOURCE) == DEFAULT_HOOKS


def test_every_key_set() -> None:
    text = hooks_json(
        {
            "remote": "https://example.invalid/hermes-agent.git",
            "index": {"tag_pattern": r"v\d+\.\d+\.\d+(-rc\d+)?"},
            "latest": {"strategy": "bin", "command": ["hermes-latest", "--channel", "stable"]},
        }
    )

    hooks = parse(text, SOURCE)

    assert hooks == Hooks(
        remote="https://example.invalid/hermes-agent.git",
        tag_pattern=hooks.tag_pattern,
        latest=LatestRule(strategy="bin", command=("hermes-latest", "--channel", "stable")),
    )
    assert hooks.tag_pattern.pattern == r"v\d+\.\d+\.\d+(-rc\d+)?"
    assert hooks.tag_pattern.fullmatch("v0.24.0-rc1")


def test_a_pattern_of_200_characters_is_accepted() -> None:
    pattern = "v" + "[0-9]" * 39 + "x" * 4

    assert len(pattern) == 200
    assert parse(hooks_json({"index": {"tag_pattern": pattern}}), SOURCE).tag_pattern.pattern == (
        pattern
    )


def test_a_command_is_kept_while_the_strategy_is_highest() -> None:
    text = hooks_json({"latest": {"strategy": "highest", "command": ["hermes-latest"]}})

    assert parse(text, SOURCE).latest == LatestRule(strategy="highest", command=("hermes-latest",))


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param("", "not valid JSON", id="empty file"),
        pytest.param("{", "not valid JSON", id="not JSON"),
        pytest.param("[" * 100_000, "not valid JSON", id="nested too deep"),
        pytest.param("[]", "the top level must be a JSON object", id="top level an array"),
        pytest.param(json.dumps({"node": {}}), "node is not a known key", id="unknown tool"),
        pytest.param(hooks_json(None), "hermes must be a JSON object", id="hermes null"),
        pytest.param(hooks_json([]), "hermes must be a JSON object", id="hermes an array"),
        pytest.param(
            hooks_json({"colour": "red"}), "hermes.colour is not a known key", id="unknown key"
        ),
        pytest.param(hooks_json({"remote": 1}), "hermes.remote must be", id="remote a number"),
        pytest.param(hooks_json({"remote": None}), "hermes.remote must be", id="remote null"),
        pytest.param(hooks_json({"remote": ""}), "hermes.remote must be", id="remote empty"),
        pytest.param(
            hooks_json({"remote": "--upload-pack=x"}), "hermes.remote must be", id="remote option"
        ),
        pytest.param(
            hooks_json({"index": "v.*"}), "hermes.index must be a JSON object", id="index"
        ),
        pytest.param(
            hooks_json({"index": {"pattern": "v.*"}}),
            "hermes.index.pattern is not a known key",
            id="unknown index key",
        ),
        pytest.param(
            hooks_json({"index": {"tag_pattern": 1}}),
            "hermes.index.tag_pattern must be a string",
            id="pattern a number",
        ),
        pytest.param(
            hooks_json({"index": {"tag_pattern": "v" * 201}}),
            "hermes.index.tag_pattern is longer than 200 characters",
            id="pattern too long",
        ),
        pytest.param(
            hooks_json({"index": {"tag_pattern": "v(\\d+"}}),
            "hermes.index.tag_pattern does not compile",
            id="pattern does not compile",
        ),
        pytest.param(
            hooks_json({"index": {"tag_pattern": "a{4294967296}"}}),
            "hermes.index.tag_pattern does not compile",
            id="pattern repeat too large",
        ),
        pytest.param(
            hooks_json({"latest": "bin"}),
            "hermes.latest must be a JSON object",
            id="latest a string",
        ),
        pytest.param(
            hooks_json({"latest": {"when": "daily"}}),
            "hermes.latest.when is not a known key",
            id="unknown latest key",
        ),
        pytest.param(
            hooks_json({"latest": {"strategy": "newest"}}),
            'hermes.latest.strategy must be "highest" or "bin"',
            id="unknown strategy",
        ),
        pytest.param(
            hooks_json({"latest": {"strategy": None}}),
            'hermes.latest.strategy must be "highest" or "bin"',
            id="strategy null",
        ),
        pytest.param(
            hooks_json({"latest": {"strategy": "bin"}}),
            "hermes.latest.command must name a program",
            id="bin without a command",
        ),
        pytest.param(
            hooks_json({"latest": {"strategy": "bin", "command": []}}),
            "hermes.latest.command must name a program",
            id="bin with an empty command",
        ),
        pytest.param(
            hooks_json({"latest": {"strategy": "bin", "command": ["", "--x"]}}),
            "hermes.latest.command must name a program",
            id="bin with an empty program",
        ),
        pytest.param(
            hooks_json({"latest": {"strategy": "bin", "command": "hermes-latest"}}),
            "hermes.latest.command must be a list of strings",
            id="command a string",
        ),
        pytest.param(
            hooks_json({"latest": {"strategy": "bin", "command": ["hermes-latest", 2]}}),
            "hermes.latest.command must be a list of strings",
            id="argument a number",
        ),
        pytest.param(
            hooks_json({"latest": {"command": {"bin": "hermes-latest"}}}),
            "hermes.latest.command must be a list of strings",
            id="command an object",
        ),
    ],
)
def test_mistakes_are_usage_errors_naming_the_file_and_key(text: str, message: str) -> None:
    with pytest.raises(UsageError) as caught:
        parse(text, SOURCE)

    assert caught.value.exit_code == ExitCode.USAGE
    assert str(caught.value).startswith(f"{SOURCE}: ")
    assert message in str(caught.value)
