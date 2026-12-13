from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

MINUTE = 60.0
HOUR = 3600.0


@dataclass
class Pace:
    per_minute: int = 60
    per_hour: int = 400
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    _writes: deque[float] = field(default_factory=deque)

    def before(self, writes: int) -> None:
        for _ in range(writes):
            self._one()

    def _one(self) -> None:
        while True:
            now = self.clock()
            while self._writes and self._writes[0] <= now - HOUR:
                self._writes.popleft()
            in_minute = [t for t in self._writes if t > now - MINUTE]
            waits = []
            if len(in_minute) >= self.per_minute:
                waits.append(in_minute[-self.per_minute] + MINUTE - now)
            if len(self._writes) >= self.per_hour:
                waits.append(self._writes[-self.per_hour] + HOUR - now)
            if not waits:
                self._writes.append(now)
                return
            self.sleep(max(waits))
