"""A short, fixed environment for the Hermes processes this plugin starts on test installs.

A process started from the dashboard inherits everything the dashboard loaded from the live
``.env``: provider keys, bot tokens, the live ``HERMES_HOME``. A test run needs none of it, so its
environment is built from an allow-list. A block-list would pass on every secret it does not name.
"""

from __future__ import annotations

from collections.abc import Mapping

# Exact names only: a prefix match would let LANGSMITH_API_KEY or LC_SECRET_TOKEN through.
ALLOWED_NAMES: frozenset[str] = frozenset(
    {
        # finding programs and the user's folders
        "PATH", "HOME", "USER", "LOGNAME", "SHELL",
        # language and text encoding
        "LANG", "LANGUAGE", "LC_ALL", "LC_COLLATE", "LC_CTYPE", "LC_MESSAGES", "LC_MONETARY",
        "LC_NUMERIC", "LC_TIME",
        # time zone and temporary files
        "TZ", "TMPDIR",
    }
)  # fmt: skip


def clean_env(source: Mapping[str, str], extra: Mapping[str, str] | None = None) -> dict[str, str]:
    """The allow-listed variables of ``source``, then ``extra``, whose values win."""
    env = {name: value for name, value in source.items() if name in ALLOWED_NAMES}
    env.update(extra or {})
    return env
