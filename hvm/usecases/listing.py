"""``hvm list``: the live install, what runs in this folder (``-c``), the default (``-d``) and,
with ``--available``, the Hermes versions of the version index; as text, plain lines or JSON.

The version index is the tags of a git remote: ``hermes.remote`` in ``hooks.json``, else the live
checkout's origin, filtered by ``hermes.index.tag_pattern``. ``list`` caches it in
``cache/index.json`` for an hour (``--refresh`` fetches it again). The index helpers here also
serve ``pin`` and ``__complete``, which read the cache only, never the network.
"""

from __future__ import annotations

import argparse
import dataclasses
import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from hvm.config import OWNER_ONLY, write_text_atomic
from hvm.context import Context
from hvm.core import render
from hvm.core.errors import HvmError, InvalidVersion, NetworkError, UsageError
from hvm.core.hooks import DEFAULT_HOOKS, Hooks
from hvm.core.hooks import parse as parse_hooks
from hvm.core.index import (
    IndexCache,
    is_fresh,
    is_index_of,
    matching_versions,
    parse_cache,
    parse_ls_remote,
    render_cache,
)
from hvm.core.version import LATEST, LIVE, normalize_user, parse_release
from hvm.ports import ProcResult
from hvm.usecases.live import Live, observe, resolve_at

_CACHE_NAME: Final = "index.json"
_LATEST_HOOK: Final = "hermes.latest.command"
_LATEST_HOOK_TIMEOUT: Final = 30.0


def run(ctx: Context, args: argparse.Namespace) -> int:
    """List Hermes versions.

    Args:
        ctx: The command's context.
        args: ``current``, ``default``, ``available``, ``refresh`` (implies ``available``),
            ``format`` (None for human, or JSON with ``--json``) and ``tool`` (hermes is the
            only tool, so ``all`` and ``hermes`` list the same).

    Returns:
        0.

    Raises:
        UsageError: Conflicting options, a broken pin (``-c``) or invalid hooks.
        NetworkError: The version index cannot be fetched; the message gives the age of the
            cached one, when there is one.
        HvmError: No remote to list versions from, or the latest-version hook failed.
    """
    output_format = _format(args.format, json_option=args.json)
    if args.current and args.default:
        raise UsageError("--current and --default cannot be used together")
    live = observe(ctx)
    rows = [_current_row(ctx, live)] if args.current else [_live_row(live)]
    if args.available or args.refresh:
        rows = _with_index(rows, *_index(ctx, live, refresh=args.refresh))
    out = dataclasses.replace(ctx.out, json=True) if output_format == "json" else ctx.out
    text = render.plain(rows) if output_format == "plain" else render.human(rows)
    out.result(render.json_rows(rows), human=text)
    return 0


def load_hooks(ctx: Context) -> Hooks:
    """The user's hooks for the version index.

    Args:
        ctx: The command's context.

    Returns:
        The hooks in ``hooks.json``; the defaults when there is no such file.

    Raises:
        UsageError: The file cannot be read or is not valid hooks.
    """
    path = ctx.paths.hooks_json
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return DEFAULT_HOOKS
    except OSError as error:
        raise UsageError(f"cannot read {path} ({error.strerror})") from None
    return parse_hooks(data.decode("utf-8", "surrogateescape"), str(path))


def index_remote(ctx: Context, live: Live, hooks: Hooks) -> str:
    """The git remote whose tags are the version index.

    Args:
        ctx: The command's context.
        live: The live install.
        hooks: The user's hooks.

    Returns:
        ``hermes.remote`` from the hooks, else the URL of the live checkout's origin.

    Raises:
        HvmError: Neither is set.
    """
    remote = hooks.remote or ctx.git.remote_url(live.install.checkout)
    if remote is None:
        raise HvmError(
            f"cannot list Hermes versions: the live checkout {live.install.checkout} has no"
            f" origin remote; set hermes.remote in {ctx.paths.hooks_json}"
        )
    return remote


def read_cache(ctx: Context) -> IndexCache | None:
    """The cached version index, however old; never the network.

    Args:
        ctx: The command's context.

    Returns:
        The cache, or None when there is none or it is damaged.
    """
    try:
        text = _cache_path(ctx).read_bytes().decode("utf-8", "surrogateescape")
    except OSError:
        return None
    return parse_cache(text)


def versions_in(cache: IndexCache, hooks: Hooks) -> list[str]:
    """The tags of the index that are versions (``hermes.index.tag_pattern``), newest first.

    Args:
        cache: The version index.
        hooks: The user's hooks.

    Returns:
        The versions: strict releases from the highest, then other names, descending.
    """
    return matching_versions((tag.name for tag in cache.tags), hooks.tag_pattern)


def latest_of(ctx: Context, hooks: Hooks, versions: Sequence[str]) -> str | None:
    """The version that ``latest`` means.

    Args:
        ctx: The command's context.
        hooks: The user's hooks; ``hermes.latest`` decides.
        versions: The versions of the index, newest first (`versions_in`).

    Returns:
        The highest strict release among `versions` (None without one), or with the ``bin``
        strategy, the version the hook program prints on its first line.

    Raises:
        HvmError: The hook program cannot run, fails, or prints something that is not a
            version.
    """
    if hooks.latest.strategy == "highest":
        return next((version for version in versions if parse_release(version)), None)
    return _ask_latest_hook(ctx, hooks.latest.command)


def _format(chosen: str | None, *, json_option: bool) -> str:
    """The output format: ``--format``, which ``--json`` may only repeat; human by default."""
    if not json_option:
        return chosen or "human"
    if chosen not in (None, "json"):
        raise UsageError(f"--json and --format {chosen} cannot be used together")
    return "json"


def _live_row(live: Live) -> render.Row:
    return render.Row(live.identity.version, ("default", "live"), commit=live.identity.head)


def _current_row(ctx: Context, live: Live) -> render.Row:
    """What runs in the working folder, as the shim decides it, and why; a version read from a
    pin that hvm may not show is None (`hvm.core.resolve.Resolution.shown`)."""
    resolution = resolve_at(ctx, live, ctx.cwd, ctx.env)
    if resolution.state == "live":
        return render.Row(
            resolution.version or live.identity.version,
            ("current", "default", "live"),
            commit=live.identity.head,
            source=resolution.source,
        )
    version = resolution.version if resolution.shown else None
    return render.Row(version, ("current", resolution.state), source=resolution.source)


def _index(ctx: Context, live: Live, *, refresh: bool) -> tuple[list[str], str | None]:
    """The versions of the index and the latest one; fetched unless a fresh cache has them."""
    hooks = load_hooks(ctx)
    remote = index_remote(ctx, live, hooks)
    cache = read_cache(ctx)
    if cache is not None and not is_index_of(cache, remote):
        cache = None  # the index of a remote the hooks no longer name
    if refresh or cache is None or not is_fresh(cache, ctx.clock.now()):
        cache = _fetch(ctx, remote, cache)
    versions = versions_in(cache, hooks)
    return versions, latest_of(ctx, hooks, versions)


def _fetch(ctx: Context, remote: str, cached: IndexCache | None) -> IndexCache:
    """List the remote's tags and cache them in a file only its owner can read; a cache that
    cannot be written is a warning."""
    try:
        output = ctx.git.ls_remote_tags(remote)
    except NetworkError as error:
        if cached is None:
            raise
        age = render.age_text(ctx.clock.now() - cached.fetched_at)
        raise NetworkError(f"{error} (the cached version index is {age} old)") from None
    cache = IndexCache(
        remote=remote, fetched_at=ctx.clock.now(), tags=tuple(parse_ls_remote(output))
    )
    path = _cache_path(ctx)
    try:
        write_text_atomic(path, render_cache(cache), mode=OWNER_ONLY)
    except OSError as error:
        ctx.out.warn(f"cannot cache the version index in {path} ({error.strerror})")
    return cache


def _with_index(
    rows: Sequence[render.Row], versions: Sequence[str], latest: str | None
) -> list[render.Row]:
    """`rows` labelled from the index, then the index's other versions, newest first."""
    available = set(versions)

    def index_labels(version: str | None) -> tuple[str, ...]:
        labels: list[str] = []
        if version in available:
            labels.append("available")
        if version is not None and version == latest:
            labels.append("latest")
        return tuple(labels)

    shown = {row.version for row in rows}
    others = [version for version in versions if version not in shown]
    if latest is not None and latest not in shown and latest not in available:
        others.append(latest)  # named by the latest-version hook only
    labelled = [
        dataclasses.replace(row, labels=row.labels + index_labels(row.version)) for row in rows
    ]
    return labelled + [render.Row(version, index_labels(version)) for version in others]


def _ask_latest_hook(ctx: Context, command: Sequence[str]) -> str:
    """The version that the user's latest-version program prints on its first line."""
    shown = shlex.join(command)
    result = ctx.procs.run(command, env=ctx.env, timeout=_LATEST_HOOK_TIMEOUT)
    if result.returncode != 0:
        raise HvmError(f"{_LATEST_HOOK} ({shown}) failed: {_failure(result)}")
    printed = result.stdout.strip().partition("\n")[0].strip()
    try:
        version: str | None = normalize_user(printed)
    except InvalidVersion:
        version = None
    if version is None or version in (LIVE, LATEST):
        raise HvmError(
            f"{_LATEST_HOOK} ({shown}) printed {printed!r}, which is not a Hermes version"
        )
    return version


def _failure(result: ProcResult) -> str:
    """What a failed program said: its first line on standard error, else its exit status."""
    lines = [line.strip() for line in result.stderr.splitlines() if line.strip()]
    return lines[0] if lines else f"exit status {result.returncode}"


def _cache_path(ctx: Context) -> Path:
    return ctx.paths.cache / _CACHE_NAME
