import json

from ..engine.config import DATA_DIR
from .room import Door, Room


def load_rooms() -> dict[str, Room]:
    """Wczytuje data/rooms/*.json i sprawdza spójność grafu pokoi."""
    rooms: dict[str, Room] = {}
    for path in sorted((DATA_DIR / "rooms").glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        rooms[raw["id"]] = Room(
            id=raw["id"],
            name=raw["name"],
            width=raw["width"],
            bg=raw.get("bg", f"bg_{raw['id']}"),
            color=tuple(raw.get("color", (60, 60, 60))),
            spawns=raw.get("spawns", {}),
            doors=[Door(**d) for d in raw.get("doors", [])],
        )
    for room in rooms.values():
        for door in room.doors:
            if door.to not in rooms:
                raise ValueError(f"{room.id}: drzwi prowadzą do nieznanego pokoju '{door.to}'")
            if door.spawn not in rooms[door.to].spawns:
                raise ValueError(f"{room.id}: pokój '{door.to}' nie ma punktu startu '{door.spawn}'")
    return rooms
