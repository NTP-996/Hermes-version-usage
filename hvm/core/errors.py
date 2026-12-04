"""hvm's error types. Each carries the exit code shared by the CLI and the generated shims."""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    """Process exit codes, part of hvm's public contract: scripts and the dashboard rely on them."""

    OK = 0
    ERROR = 1
    USAGE = 2
    REFUSED = 3
    NOT_INSTALLED = 4
    NEEDS_CONFIRMATION = 5
    SWITCH_PENDING = 6
    NETWORK = 7
    HERMES_STEP_FAILED = 8
    BUSY = 75
    TARGET_MISSING = 127


class HvmError(Exception):
    """Base class: the message is shown to the user as is, the exit code ends the process."""

    exit_code: ExitCode = ExitCode.ERROR


class UsageError(HvmError):
    """Bad arguments or bad input files written by the user."""

    exit_code = ExitCode.USAGE


class InvalidVersion(UsageError):
    """A version string that is not a safe Hermes version or tag name."""


class PinError(UsageError):
    """An unusable `.hermes-version` file: no directive, a bad version or a broken extends chain."""


class Refused(HvmError):
    """A safety check refused the operation; the message says why and what to do instead."""

    exit_code = ExitCode.REFUSED


class NotInstalled(HvmError):
    """The requested Hermes version is unknown or not installed here."""

    exit_code = ExitCode.NOT_INSTALLED


class NetworkError(HvmError):
    """A remote could not be reached or answered unexpectedly."""

    exit_code = ExitCode.NETWORK


class Busy(HvmError):
    """Another hvm operation holds the lock."""

    exit_code = ExitCode.BUSY
