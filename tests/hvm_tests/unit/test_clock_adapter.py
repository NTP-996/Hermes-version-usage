"""Tests for hvm.adapters.clock: the Clock port on the system clock."""

from __future__ import annotations

import time

from hvm.adapters.clock import SystemClock


def test_now_is_the_system_time_in_seconds_since_the_epoch() -> None:
    before = time.time()

    now = SystemClock().now()

    assert before <= now <= time.time()
