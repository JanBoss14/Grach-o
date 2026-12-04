from dataclasses import dataclass, field

from .config import START_ROOM


@dataclass
class GameState:
    """Wspólny stan gry. Zmiana pól = zmiana kontraktu A↔B (osobny PR)."""

    room: str = START_ROOM
    flags: set[str] = field(default_factory=set)
    inventory: list[str] = field(default_factory=list)
    notes: set[str] = field(default_factory=set)
    battery: float = 100.0  # procent
    unease: int = 0  # ukryty licznik niepokoju
