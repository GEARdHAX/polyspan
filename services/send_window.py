"""The optional sending window: real emails go out only between two times of day in one timezone.

`SEND_WINDOW=09:00-18:00` with `SEND_TIMEZONE=Europe/Berlin`. The start is included, the end is not. A window may
cross midnight (`22:00-06:00`). It only ever blocks sending: it knows nothing about the safety locks and cannot open
them. Callers pass the current time in, so nothing here reads the clock.
"""
import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

WINDOW_RE = re.compile(r'([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)')


@dataclass(frozen=True)
class SendWindow:
    start: time
    end: time
    zone: ZoneInfo

    def __str__(self):
        return f"{self.start:%H:%M}-{self.end:%H:%M} {self.zone.key}"

    def is_open(self, now):
        local = now.astimezone(self.zone).time()
        if self.start < self.end:
            return self.start <= local < self.end
        return local >= self.start or local < self.end

    def next_open(self, now):
        """The first minute after `now` at which the window is open, in the window's timezone.

        Steps through real (UTC) minutes, so it agrees with `is_open` on days when the clocks change.
        """
        moment = now.astimezone(timezone.utc).replace(second=0, microsecond=0) + timedelta(minutes=1)
        while not self.is_open(moment):
            moment += timedelta(minutes=1)
        return moment.astimezone(self.zone)

    def refusal(self, now):
        """Why sending is not allowed at `now`, or None when the window is open."""
        if self.is_open(now):
            return None
        return (f"it is {now.astimezone(self.zone):%H:%M} and the sending window is {self}. "
                f"It next opens {self.next_open(now):%a %Y-%m-%d %H:%M %Z}.")


def load_window(window, zone):
    """SendWindow from the two settings, or None when both are empty. Raises ValueError if they are not usable."""
    window, zone = (window or '').strip(), (zone or '').strip()
    if not window and not zone:
        return None
    if not window or not zone:
        raise ValueError("set both SEND_WINDOW and SEND_TIMEZONE, or neither")
    match = WINDOW_RE.fullmatch(window)
    if not match:
        raise ValueError(f"SEND_WINDOW={window!r} is not a window like 09:00-18:00")
    h1, m1, h2, m2 = map(int, match.groups())
    if (h1, m1) == (h2, m2):
        raise ValueError(f"SEND_WINDOW={window!r} starts and ends at the same time")
    try:
        info = ZoneInfo(zone)
    except (ValueError, OSError, LookupError):   # unknown name, a path, or a folder of zones such as "Europe"
        raise ValueError(f"SEND_TIMEZONE={zone!r} was not found (use a name such as Europe/Berlin; if the name is "
                         "right, run: pip install -r requirements.txt)") from None
    return SendWindow(time(h1, m1), time(h2, m2), info)


def utc_now():
    return datetime.now(timezone.utc)
