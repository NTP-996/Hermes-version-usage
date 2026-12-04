"""The environment handed to Hermes processes this plugin starts on test installs."""

import pytest

from version_usage.run_env import ALLOWED_NAMES, clean_env

DASHBOARD_ENV = {
    "PATH": "/usr/local/bin:/usr/bin",
    "HOME": "/home/someone",
    "USER": "someone",
    "LOGNAME": "someone",
    "SHELL": "/bin/zsh",
    "LANG": "en_US.UTF-8",
    "LC_ALL": "en_US.UTF-8",
    "TZ": "Europe/Paris",
    "TMPDIR": "/var/tmp",
    "OPENROUTER_API_KEY": "sk-or-secret",
    "ANTHROPIC_API_KEY": "sk-ant-secret",
    "TELEGRAM_BOT_TOKEN": "123:secret",
    "SUDO_PASSWORD": "hunter2",
    "GITHUB_TOKEN": "ghp_secret",
    "SSH_AUTH_SOCK": "/run/user/1000/keyring/ssh",
    "HERMES_HOME": "/home/someone/.hermes",
    "HERMES_REDACT_SECRETS": "0",
    "PYTHONPATH": "/home/someone/.hermes/hermes-agent",
    "VIRTUAL_ENV": "/home/someone/.hermes/installs/abc/venv",
    "CLAUDE_CODE_OAUTH_TOKEN": "sk-ant-oat-secret",
    "HTTPS_PROXY": "http://user:password@proxy.example:3128",
}


def test_only_the_allow_listed_variables_are_kept() -> None:
    env = clean_env(DASHBOARD_ENV)

    assert env == {
        "PATH": "/usr/local/bin:/usr/bin",
        "HOME": "/home/someone",
        "USER": "someone",
        "LOGNAME": "someone",
        "SHELL": "/bin/zsh",
        "LANG": "en_US.UTF-8",
        "LC_ALL": "en_US.UTF-8",
        "TZ": "Europe/Paris",
        "TMPDIR": "/var/tmp",
    }


@pytest.mark.parametrize(
    "name",
    [
        "PATH_TO_SECRETS",
        "HOMEBREW_GITHUB_API_TOKEN",
        "LANGSMITH_API_KEY",
        "LC_SECRET_TOKEN",
        "TZ_TOKEN",
        "USER_PASSWORD",
        "path",
    ],
)
def test_a_name_that_only_resembles_an_allowed_one_is_dropped(name: str) -> None:
    assert clean_env({name: "secret", "PATH": "/usr/bin"}) == {"PATH": "/usr/bin"}


def test_a_variable_missing_from_the_source_is_not_invented() -> None:
    assert clean_env({"PATH": "/usr/bin"}) == {"PATH": "/usr/bin"}


def test_extra_variables_are_added_and_win_over_the_source() -> None:
    env = clean_env({"PATH": "/usr/bin", "TMPDIR": "/tmp"}, {"TMPDIR": "/run/trial", "TRIAL": "1"})

    assert env == {"PATH": "/usr/bin", "TMPDIR": "/run/trial", "TRIAL": "1"}


def test_the_source_is_left_unchanged() -> None:
    source = {"PATH": "/usr/bin", "OPENROUTER_API_KEY": "sk-or-secret"}

    clean_env(source, {"TRIAL": "1"})

    assert source == {"PATH": "/usr/bin", "OPENROUTER_API_KEY": "sk-or-secret"}


def test_the_allow_list_names_no_credential_or_hermes_variable() -> None:
    suspicious = ("KEY", "TOKEN", "SECRET", "PASSWORD", "HERMES", "PYTHON", "AUTH", "PROXY")

    assert [name for name in ALLOWED_NAMES if any(word in name for word in suspicious)] == []
