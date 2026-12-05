import math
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


ITEM_DRAW_SIZE = {"flashlight": (24, 10), "battery": (8, 17), "key_cellar": (24, 12)}  # rozmiar przedmiotu leżącego w szafie
ITEM_DRAW_DEFAULT = (12, 12)
ITEM_DRAW_SPRITES = {"key_cellar": "klucz_piwnica"}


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
    player_height: int = 102  # wysokość postaci w tym pokoju (dopasowana do wielkości drzwi)
    floor_y: int = FLOOR_Y  # linia stóp gracza w tym pokoju (dobierana do namalowanej podłogi)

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
            if obj.shows_items and index >= obj.frames - 2:
                self._draw_loot(surface, obj, cam_x, flags)

    def draw_foreground(self, surface: pygame.Surface, cam_x: int) -> None:
        if self.id != "pralnia":
            return
        basket = next((obj for obj in self.objects if obj.id == "kosz_pralnia"), None)
        if basket is None:
            return
        sprite = assets.image("kosz_na_pranie_layred_nad_gracza", basket.size)
        surface.blit(sprite, (basket.rect.x - cam_x, basket.rect.y))

    def _draw_loot(self, surface: pygame.Surface, obj: Interactable, cam_x: int, flags: set[str]) -> None:
        """Przedmioty w otwartej szafie, z delikatnym pulsującym błyskiem, żeby było je widać w ciemności."""
        items = obj.remaining_items(flags)
        pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 380)
        floor = obj.rect.top + int(obj.rect.height * 0.30) - 1  # górna półka szafy, nad głową gracza
        for n, item in enumerate(items):
            w, h = ITEM_DRAW_SIZE.get(item, ITEM_DRAW_DEFAULT)
            cx = obj.rect.centerx - cam_x + (n - (len(items) - 1) / 2) * 30
            halo = pygame.Surface((w + 16, h + 16), pygame.SRCALPHA)
            for r in range(8, 0, -2):
                pygame.draw.ellipse(halo, (255, 235, 190, int((18 + 30 * pulse) * (9 - r) / 8)), halo.get_rect().inflate(-(8 - r) * 2, -(8 - r) * 2))
            surface.blit(halo, (cx - w // 2 - 8, floor - h - 8))
            sprite_name = ITEM_DRAW_SPRITES.get(item, f"item_{item}")
            if assets.exists(sprite_name):
                surface.blit(assets.image(sprite_name, (w, h)), (cx - w // 2, floor - h))
            else:  # brak ikony: mały błysk
                pygame.draw.rect(surface, (200, 170, 90), (cx - 3, floor - 6, 6, 6))
