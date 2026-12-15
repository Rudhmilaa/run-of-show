"""Build the seeded fixtures. Running this module rewrites shared/fixtures."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

SEED = 20261215
ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = ROOT / "shared" / "fixtures"

FILLER_TITLES = [
    "Margin Notes on the City",
    "Paper Grain and Other Constraints",
    "The Quiet Index",
    "Folding a Map in Public",
    "Ink That Survives Rain",
    "A Room of One's Deadline",
    "Footnotes from the Ferry",
    "Setting Type by Ear",
    "The Second Proof",
    "Binding as a Civic Act",
    "What the Caption Left Out",
    "Grid Systems for Small Halls",
    "Reading the Colophon",
    "A Short History of the Blue Pencil",
    "Desk Copies and Other Myths",
    "The Printer's Lunch",
    "Wayfinding without a Lobby",
    "Serial Commas, Serial Rooms",
    "Field Recording for Editors",
    "The Last Galley",
    "Cataloging a Moving Target",
    "Lights, Lectern, Ledger",
    "A Workshop on White Space",
    "Keeping the Running Order",
    "Proofs, Pies, and Page Counts",
    "The Annotated Corridor",
    "How a Schedule Learns",
    "Portals, Passes, and Lanyards",
    "Transcription after Dark",
    "The River Style Sheet",
    "Small Rooms, Exact Words",
    "A Primer on House Style",
    "Errata as a Design Practice",
    "Listening for the Next Panel",
    "The Unmarked Door",
    "Carbon Paper Economics",
    "Seating Charts and Second Thoughts",
    "The Morning Dispatch",
    "Notes toward a Better Handout",
    "Closing the Loop on Copy",
]

FILLER_SPEAKERS = [
    ("mina-cho", "Mina Cho"),
    ("elio-vargas", "Elio Vargas"),
    ("ruth-penhaligon", "Ruth Penhaligon"),
    ("noah-ikejiani", "Noah Ikejiani"),
    ("petra-lang", "Petra Lang"),
    ("calvin-broome", "Calvin Broome"),
    ("ines-moreau", "Ines Moreau"),
    ("hugo-brandt", "Hugo Brandt"),
    ("leila-nassif", "Leila Nassif"),
    ("owen-prieto", "Owen Prieto"),
    ("saskia-holm", "Saskia Holm"),
    ("jamal-adebayo", "Jamal Adebayo"),
    ("freya-moss", "Freya Moss"),
    ("theo-marchetti", "Theo Marchetti"),
    ("annette-kwon", "Annette Kwon"),
    ("boris-leclerc", "Boris Leclerc"),
    ("chioma-nwachukwu", "Chioma Nwachukwu"),
    ("david-serrano", "David Serrano"),
    ("esme-gold", "Esme Gold"),
    ("farid-hassan", "Farid Hassan"),
    ("greta-paulsen", "Greta Paulsen"),
    ("hiroshi-mori", "Hiroshi Mori"),
    ("isla-kent", "Isla Kent"),
    ("jules-oberlin", "Jules Oberlin"),
    ("kira-santos", "Kira Santos"),
    ("leo-markovic", "Leo Markovic"),
    ("maya-ellison", "Maya Ellison"),
    ("nils-berg", "Nils Berg"),
    ("olivia-tran", "Olivia Tran"),
    ("paolo-ricci", "Paolo Ricci"),
    ("quinn-harper", "Quinn Harper"),
    ("rosa-mendez", "Rosa Mendez"),
    ("simon-pfeiffer", "Simon Pfeiffer"),
    ("tara-qureshi", "Tara Qureshi"),
    ("umar-siddiq", "Umar Siddiq"),
    ("vera-novak", "Vera Novak"),
    ("willa-choi", "Willa Choi"),
    ("xavier-bloom", "Xavier Bloom"),
    ("yara-hassan", "Yara Hassan"),
    ("zora-nel", "Zora Nel"),
]

# Lecture B includes whiteboards and power so Index Surgery's published room is legal.
# The loft is the only other room with both, and Binding Lab locks it.
ROOMS = [
    {"id": "main-hall", "name": "Main Hall", "capacity": 320, "features": ["stage", "slides", "recording"]},
    {
        "id": "lecture-b",
        "name": "Lecture B",
        "capacity": 160,
        "features": ["slides", "recording", "whiteboards", "power"],
    },
    {"id": "lecture-c", "name": "Lecture C", "capacity": 90, "features": ["slides"]},
    {"id": "river", "name": "River Room", "capacity": 70, "features": ["slides", "hybrid"]},
    {"id": "loft", "name": "Workshop Loft", "capacity": 32, "features": ["whiteboards", "power"]},
    {"id": "studio", "name": "Studio", "capacity": 20, "features": ["whiteboards", "recording"]},
]

ROOM_FILL = {
    "main-hall": {"attendees": 160, "features": ["slides", "recording"]},
    "lecture-b": {"attendees": 70, "features": ["slides", "recording"]},
    "lecture-c": {"attendees": 45, "features": ["slides"]},
    "river": {"attendees": 36, "features": ["slides"]},
    "loft": {"attendees": 22, "features": ["whiteboards"]},
    "studio": {"attendees": 12, "features": ["whiteboards"]},
}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _overlaps(start: int, end: int, other_start: int, other_end: int) -> bool:
    return start < other_end and other_start < end


def _spine() -> tuple[list[dict], list[dict]]:
    wide = [{"start_slot": 0, "end_slot": 36}]
    speakers = [
        {"id": "ava-quist", "name": "Ava Quist", "availability": wide},
        {"id": "sam-okada", "name": "Sam Okada", "availability": wide},
        {"id": "alex-okonkwo", "name": "Alex Okonkwo", "availability": wide},
        {"id": "jordan-hale", "name": "Jordan Hale", "availability": [{"start_slot": 26, "end_slot": 28}]},
        {"id": "riley-chen", "name": "Riley Chen", "availability": [{"start_slot": 20, "end_slot": 26}]},
        {"id": "morgan-feld", "name": "Morgan Feld", "availability": wide},
        {"id": "nina-basu", "name": "Nina Basu", "availability": wide},
        {"id": "harper-doyle", "name": "Harper Doyle", "availability": wide},
        {"id": "chris-amari", "name": "Chris Amari", "availability": wide},
        {"id": "lane-vogel", "name": "Lane Vogel", "availability": wide},
    ]
    sessions = [
        {
            "id": "plenary",
            "title": "Plenary: What We Owe the Reader",
            "speaker_ids": ["ava-quist"],
            "duration_slots": 5,
            "attendees": 280,
            "required_features": ["slides", "recording", "stage"],
            "original_room_id": "main-hall",
            "original_start_slot": 14,
        },
        {
            "id": "sponsor-showcase",
            "title": "Sponsor Showcase",
            "speaker_ids": ["sam-okada"],
            "duration_slots": 3,
            "attendees": 40,
            "required_features": ["slides"],
            "original_room_id": "main-hall",
            "original_start_slot": 19,
        },
        {
            "id": "atlas",
            "title": "Atlas Migration Stories",
            "speaker_ids": ["alex-okonkwo"],
            "duration_slots": 4,
            "attendees": 140,
            "required_features": ["slides", "recording"],
            "original_room_id": "main-hall",
            "original_start_slot": 22,
        },
        {
            "id": "live-editorial",
            "title": "Live Editorial Desk",
            "speaker_ids": ["jordan-hale"],
            "duration_slots": 2,
            "attendees": 80,
            "required_features": ["slides", "recording"],
            "original_room_id": "main-hall",
            "original_start_slot": 26,
        },
        {
            "id": "metrics",
            "title": "Metrics that Matter",
            "speaker_ids": ["morgan-feld"],
            "duration_slots": 4,
            "attendees": 80,
            "required_features": ["slides", "recording"],
            "original_room_id": "lecture-b",
            "original_start_slot": 16,
        },
        {
            "id": "index-surgery",
            "title": "Hands-on Index Surgery",
            "speaker_ids": ["riley-chen"],
            "duration_slots": 6,
            "attendees": 24,
            "required_features": ["whiteboards", "power"],
            "original_room_id": "lecture-b",
            "original_start_slot": 20,
        },
        {
            "id": "galley-proofs",
            "title": "Galley Proofs",
            "speaker_ids": ["lane-vogel"],
            "duration_slots": 6,
            "attendees": 40,
            "required_features": ["slides", "recording"],
            "original_room_id": "lecture-b",
            "original_start_slot": 30,
        },
        {
            "id": "field-notes",
            "title": "Field Notes, Read Aloud",
            "speaker_ids": ["nina-basu"],
            "duration_slots": 4,
            "attendees": 110,
            "required_features": ["slides", "recording"],
            "original_room_id": "main-hall",
            "original_start_slot": 28,
        },
        {
            "id": "binding-lab",
            "title": "Binding Lab",
            "speaker_ids": ["harper-doyle"],
            "duration_slots": 16,
            "attendees": 28,
            "required_features": ["whiteboards", "power"],
            "original_room_id": "loft",
            "original_start_slot": 12,
        },
        {
            "id": "copy-desk",
            "title": "Copy Desk Clinic",
            "speaker_ids": ["chris-amari"],
            "duration_slots": 6,
            "attendees": 30,
            "required_features": ["slides", "hybrid"],
            "original_room_id": "river",
            "original_start_slot": 18,
        },
    ]
    return speakers, sessions


def _tile(length: int) -> list[int]:
    """Deterministic durations that sum to length. Prefer 60-minute blocks."""
    if length == 36:
        return [2, 2, 4, 4, 4, 4, 4, 4, 4, 4]
    patterns = {
        8: [4, 4],
        12: [4, 4, 4],
        14: [4, 4, 3, 3],
        16: [4, 4, 4, 4],
        18: [4, 4, 4, 3, 3],
        19: [4, 4, 4, 4, 3],
    }
    if length not in patterns:
        raise ValueError(f"no tile for gap of {length}")
    if sum(patterns[length]) != length:
        raise ValueError(f"tile for {length} does not sum")
    return patterns[length]


def _gaps() -> list[tuple[str, int, int]]:
    """Free ranges the filler may occupy. Reserved landings are omitted."""
    return [
        ("main-hall", 0, 14),
        ("lecture-b", 0, 16),
        ("lecture-c", 0, 19),
        ("lecture-c", 22, 36),
        ("river", 0, 18),
        ("river", 24, 36),
        ("loft", 0, 12),
        ("loft", 28, 36),
        ("studio", 0, 36),
    ]


def build_northline() -> dict:
    rng = random.Random(SEED)
    titles = FILLER_TITLES[:]
    speakers = FILLER_SPEAKERS[:]
    rng.shuffle(titles)
    rng.shuffle(speakers)
    spine_speakers, spine_sessions = _spine()
    filler_sessions: list[dict] = []
    filler_speaker_rows: list[dict] = []
    title_index = 0
    speaker_index = 0
    used_ids: set[str] = {session["id"] for session in spine_sessions}

    for room_id, gap_start, gap_end in _gaps():
        cursor = gap_start
        for duration in _tile(gap_end - gap_start):
            title = titles[title_index]
            speaker_id, speaker_name = speakers[speaker_index]
            title_index += 1
            speaker_index += 1
            session_id = _slug(title)
            if session_id in used_ids:
                session_id = f"{session_id}-2"
            used_ids.add(session_id)
            profile = ROOM_FILL[room_id]
            filler_speaker_rows.append(
                {
                    "id": speaker_id,
                    "name": speaker_name,
                    "availability": [{"start_slot": 0, "end_slot": 36}],
                }
            )
            filler_sessions.append(
                {
                    "id": session_id,
                    "title": title,
                    "speaker_ids": [speaker_id],
                    "duration_slots": duration,
                    "attendees": profile["attendees"] - rng.randrange(0, 4),
                    "required_features": list(profile["features"]),
                    "original_room_id": room_id,
                    "original_start_slot": cursor,
                }
            )
            cursor += duration
        if cursor != gap_end:
            raise RuntimeError(f"{room_id} gap ended at {cursor}, expected {gap_end}")

    if title_index != len(titles) or speaker_index != len(speakers):
        raise RuntimeError(f"used {title_index} titles and {speaker_index} speakers")

    sessions = spine_sessions + filler_sessions
    room_order = {room["id"]: index for index, room in enumerate(ROOMS)}
    sessions.sort(key=lambda item: (item["original_start_slot"], room_order[item["original_room_id"]], item["id"]))
    payload = {
        "id": "northline",
        "name": "Northline Forum",
        "seed": SEED,
        "slot_minutes": 15,
        "day_start_label": "09:00",
        "day_start_slot": 0,
        "day_end_slot": 36,
        "cutoff_slot": 16,
        "rooms": ROOMS,
        "speakers": spine_speakers + filler_speaker_rows,
        "sessions": sessions,
        "closure": {"room_id": "main-hall", "start_slot": 18, "end_slot": 28},
        "notes": "Main Hall closes from 1:30 to 4:00 p.m. Sessions that started before 1:00 p.m. stay where they are.",
        "parameters": {
            "seed": SEED,
            "slot_minutes": 15,
            "day_start": "09:00",
            "day_end": "18:00",
            "cutoff_slot": 16,
            "cutoff": "13:00",
            "closure": {"room_id": "main-hall", "start_slot": 18, "end_slot": 28, "start": "13:30", "end": "16:00"},
            "reserved_empty": [
                {"room_id": "lecture-c", "start_slot": 19, "end_slot": 22},
                {"room_id": "lecture-b", "start_slot": 26, "end_slot": 30},
                {"room_id": "main-hall", "start_slot": 32, "end_slot": 36},
            ],
        },
    }
    _assert_northline(payload)
    return payload


def build_over_capacity() -> dict:
    wide = [{"start_slot": 0, "end_slot": 8}]
    return {
        "id": "over-capacity",
        "name": "Not enough seats",
        "seed": SEED,
        "slot_minutes": 15,
        "day_start_label": "09:00",
        "day_start_slot": 0,
        "day_end_slot": 8,
        "cutoff_slot": 2,
        "rooms": [
            {"id": "hall", "name": "Hall", "capacity": 100, "features": ["slides", "recording"]},
            {"id": "seminar", "name": "Seminar", "capacity": 20, "features": ["slides"]},
        ],
        "speakers": [
            {"id": "ada-fern", "name": "Ada Fern", "availability": wide},
            {"id": "ben-ito", "name": "Ben Ito", "availability": wide},
            {"id": "cira-holm", "name": "Cira Holm", "availability": wide},
            {"id": "dev-patel", "name": "Dev Patel", "availability": wide},
        ],
        "sessions": [
            {
                "id": "welcome",
                "title": "Welcome",
                "speaker_ids": ["ada-fern"],
                "duration_slots": 2,
                "attendees": 40,
                "required_features": ["slides"],
                "original_room_id": "hall",
                "original_start_slot": 0,
            },
            {
                "id": "already-going",
                "title": "Already Going",
                "speaker_ids": ["ben-ito"],
                "duration_slots": 2,
                "attendees": 12,
                "required_features": ["slides"],
                "original_room_id": "seminar",
                "original_start_slot": 0,
            },
            {
                "id": "town-hall",
                "title": "Town Hall",
                "speaker_ids": ["cira-holm"],
                "duration_slots": 2,
                "attendees": 80,
                "required_features": ["slides"],
                "original_room_id": "hall",
                "original_start_slot": 2,
            },
            {
                "id": "office-hours",
                "title": "Office Hours",
                "speaker_ids": ["dev-patel"],
                "duration_slots": 2,
                "attendees": 15,
                "required_features": ["slides"],
                "original_room_id": "hall",
                "original_start_slot": 4,
            },
        ],
        "closure": {"room_id": "hall", "start_slot": 2, "end_slot": 8},
        "notes": "The hall closes at 9:30 a.m. Town Hall needs 80 seats and the seminar holds 20.",
        "parameters": {
            "seed": SEED,
            "slot_minutes": 15,
            "day_start": "09:00",
            "day_end_slot": 8,
            "cutoff_slot": 2,
            "closure": {"room_id": "hall", "start_slot": 2, "end_slot": 8},
        },
    }


def _assert_northline(payload: dict) -> None:
    sessions = payload["sessions"]
    if len(sessions) != 50:
        raise AssertionError(f"expected 50 sessions, found {len(sessions)}")
    rooms = {room["id"]: room for room in payload["rooms"]}
    speakers = {speaker["id"]: speaker for speaker in payload["speakers"]}
    by_room: dict[str, list[tuple[int, int, str]]] = {room_id: [] for room_id in rooms}
    for session in sessions:
        start = session["original_start_slot"]
        end = start + session["duration_slots"]
        room = rooms[session["original_room_id"]]
        if end > payload["day_end_slot"] or start < 0:
            raise AssertionError(f"{session['id']} is outside the day")
        if session["attendees"] > room["capacity"]:
            raise AssertionError(f"{session['id']} overfills {room['id']}")
        missing = [feature for feature in session["required_features"] if feature not in room["features"]]
        if missing:
            raise AssertionError(f"{session['id']} missing {missing} in {room['id']}")
        for speaker_id in session["speaker_ids"]:
            windows = speakers[speaker_id]["availability"]
            if not any(window["start_slot"] <= start and end <= window["end_slot"] for window in windows):
                raise AssertionError(f"{session['id']} is outside speaker availability")
        for other_start, other_end, other_id in by_room[room["id"]]:
            if _overlaps(start, end, other_start, other_end):
                raise AssertionError(f"{session['id']} overlaps {other_id} in {room['id']}")
        by_room[room["id"]].append((start, end, session["id"]))

    reserved = [
        ("lecture-c", 19, 22),
        ("lecture-b", 26, 30),
        ("main-hall", 32, 36),
    ]
    for room_id, start, end in reserved:
        for other_start, other_end, other_id in by_room[room_id]:
            if _overlaps(start, end, other_start, other_end):
                raise AssertionError(f"reserved {room_id} [{start},{end}) holds {other_id}")

    closure = payload["closure"]
    displaced = []
    locked_conflicts = []
    for session in sessions:
        start = session["original_start_slot"]
        end = start + session["duration_slots"]
        hits = (
            session["original_room_id"] == closure["room_id"]
            and _overlaps(start, end, closure["start_slot"], closure["end_slot"])
        )
        if not hits:
            continue
        if start < payload["cutoff_slot"]:
            locked_conflicts.append(session["id"])
        else:
            displaced.append(session["id"])
    if displaced != ["sponsor-showcase", "atlas", "live-editorial"] and set(displaced) != {
        "sponsor-showcase",
        "atlas",
        "live-editorial",
    }:
        raise AssertionError(f"unexpected displaced sessions: {displaced}")
    if locked_conflicts != ["plenary"]:
        raise AssertionError(f"unexpected locked conflicts: {locked_conflicts}")


def write_fixtures() -> None:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    northline = build_northline()
    again = build_northline()
    if northline != again:
        raise AssertionError("northline fixture is not reproducible")
    over = build_over_capacity()
    (FIXTURE_DIR / "northline.json").write_text(json.dumps(northline, indent=2) + "\n")
    (FIXTURE_DIR / "over_capacity.json").write_text(json.dumps(over, indent=2) + "\n")


if __name__ == "__main__":
    write_fixtures()
    print(f"wrote fixtures to {FIXTURE_DIR}")
