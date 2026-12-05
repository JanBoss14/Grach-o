from dataclasses import dataclass, field

import pygame

from ..engine import assets
from ..engine.config import FLOOR_Y, HEIGHT, WIDTH
from .interactables import Interactable

DOOR_SIZE = (66, 112)
DOOR_FRAMES = 8  # prop_door.png: 0 = zamknięte ... 7 = otwarte na oścież
NOTE_DESATURATION = 0.65


@dataclass
class Door:
    x: int  # lewa krawędź
    to: str  # id pokoju docelowego
    spawn: str  # nazwa punktu startu w pokoju docelowym
    label: str = ""
    requires: str | None = None  # id przedmiotu (klucza), którego wymagają drzwi
    locked_text: str = ""
    size: tuple = DOOR_SIZE
    y: int = FLOOR_Y  # dolna krawędź drzwi
    sprite: str = "prop_door"
    baked: bool = False  # True: drzwi są namalowane na tle, nie rysujemy sprite'a

    def __post_init__(self):
        self.size = tuple(self.size)

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(self.x, self.y - self.size[1], *self.size)


@dataclass
class Room:
    id: str
    name: str
    width: int
    bg: str
    color: tuple
    spawns: dict[str, int] = field(default_factory=dict)
    doors: list[Door] = field(default_factory=list)
    objects: list[Interactable] = field(default_factory=list)

    def draw_background(self, surface: pygame.Surface, cam_x: int) -> None:
        bg = assets.image(self.bg, (self.width, HEIGHT), self.color)
        surface.blit(bg, (-cam_x, 0))
        if not assets.exists(self.bg):
            # prostokąty zastępcze: podłoga, pasy co 120 px (widać przewijanie) i nazwa pokoju
            pygame.draw.rect(surface, (20, 20, 24), (0, FLOOR_Y, WIDTH, HEIGHT - FLOOR_Y))
            for x in range(0, self.width, 120):
                pygame.draw.line(surface, (70, 70, 76), (x - cam_x, 0), (x - cam_x, HEIGHT), 1)
            surface.blit(assets.text(f"{self.name} ({self.id})", size=12), (8, 32))

    def draw_doors(self, surface: pygame.Surface, cam_x: int, positions: dict[str, float] | None = None) -> None:
        """positions: klucz drzwi ("pokój>cel") -> klatka animacji (0 = zamknięte)."""
        for door in self.doors:
            if door.baked:
                continue
            frames = assets.frames(door.sprite, door.size, DOOR_FRAMES, (110, 80, 50), "drzwi")
            index = int(round((positions or {}).get(f"{self.id}>{door.to}", 0.0)))
            surface.blit(frames[min(index, len(frames) - 1)], (door.x - cam_x, door.rect.y))

    def draw_objects(
        self,
        surface: pygame.Surface,
        cam_x: int,
        flags: set[str],
        hiding_in: str | None = None,
        anim: dict[str, float] | None = None,
    ) -> None:
        """anim: id obiektu -> klatka animacji (dla obiektów z więcej niż 2 klatkami, np. szafy)."""
        for obj in self.objects:
            if not obj.visible(flags):
                continue
            if obj.baked and obj.frame(flags, hiding_in) == 0:
                continue  # obiekt namalowany na tle; rysujemy dopiero stan "otwarty"
            frames = assets.frames(obj.sprite, obj.size, obj.frames, obj.color, obj.label)
            index = obj.frame(flags, hiding_in)
            if obj.frames > 2:
                index = int(round((anim or {}).get(obj.id, 0 if obj.type == "container" else index * (obj.frames - 1))))
            sprite = frames[max(0, min(index, len(frames) - 1))]
            if obj.sprite == "kartka_na_stole_oddalona":
                grayscale = pygame.transform.grayscale(sprite)
                grayscale.set_alpha(round(255 * NOTE_DESATURATION))
                sprite = sprite.copy()
                sprite.blit(grayscale, (0, 0))
            surface.blit(sprite, (obj.rect.x - cam_x, obj.rect.y))
