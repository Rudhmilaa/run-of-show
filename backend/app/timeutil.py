"""Clock labels for integer slots. Slot 0 is day_start."""

from __future__ import annotations


def _parts(slot: int, slot_minutes: int, day_start: str) -> tuple[str, str]:
    hours, minutes = (int(part) for part in day_start.split(":"))
    total = hours * 60 + minutes + slot * slot_minutes
    clock_hour, clock_minute = divmod(total, 60)
    suffix = "p.m." if clock_hour >= 12 else "a.m."
    hour12 = clock_hour % 12 or 12
    hm = f"{hour12}:{clock_minute:02d}"
    return hm, suffix


def slot_label(slot: int, slot_minutes: int, day_start: str = "09:00") -> str:
    hm, suffix = _parts(slot, slot_minutes, day_start)
    return f"{hm} {suffix}"


def range_label(start: int, end: int, slot_minutes: int, day_start: str = "09:00") -> str:
    start_hm, start_suffix = _parts(start, slot_minutes, day_start)
    end_hm, end_suffix = _parts(end, slot_minutes, day_start)
    if start_suffix == end_suffix:
        return f"{start_hm}–{end_hm} {start_suffix}"
    return f"{start_hm} {start_suffix}–{end_hm} {end_suffix}"


def shift_label(slots: int, slot_minutes: int) -> str:
    minutes = abs(slots) * slot_minutes
    hours, mins = divmod(minutes, 60)
    sign = "+" if slots > 0 else "−" if slots < 0 else ""
    if hours and mins:
        body = f"{hours}h{mins:02d}"
    elif hours:
        body = f"{hours}h"
    else:
        body = f"{mins}m"
    return f"{sign}{body}"
