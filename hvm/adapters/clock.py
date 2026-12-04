"""The Clock port on the system clock."""

from __future__ import annotations

import time


class SystemClock:
    """Reads the system's wall clock."""

    def now(self) -> float:
        """Seconds since the epoch, as `time.time` gives them."""
        return time.time()
