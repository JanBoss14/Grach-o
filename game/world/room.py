from dataclasses import dataclass, field

import pygame

from ..engine import assets
from ..engine.config import FLOOR_Y, HEIGHT, WIDTH

DOOR_SIZE = (32, 64)


@dataclass
class Door:
    x: int  # lewa krawędź
    to: str  # id pokoju docelowego
    spawn: str  # nazwa punktu startu w pokoju docelowym
    label: str = ""

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(self.x, FLOOR_Y - DOOR_SIZE[1], *DOOR_SIZE)


@dataclass
class Room:
    id: str
    name: str
    width: int
    bg: str
    color: tuple
    spawns: dict[str, int] = field(default_factory=dict)
    doors: list[Door] = field(default_factory=list)

    def draw_background(self, surface: pygame.Surface, cam_x: int) -> None:
        bg = assets.image(self.bg, (self.width, HEIGHT), self.color)
        surface.blit(bg, (-cam_x, 0))
        if not assets.exists(self.bg):
            # prostokąty zastępcze: podłoga, pasy co 120 px (widać przewijanie) i nazwa pokoju
            pygame.draw.rect(surface, (20, 20, 24), (0, FLOOR_Y, WIDTH, HEIGHT - FLOOR_Y))
            for x in range(0, self.width, 120):
                pygame.draw.line(surface, (70, 70, 76), (x - cam_x, 0), (x - cam_x, HEIGHT), 1)
            surface.blit(assets.text(f"{self.name} ({self.id})", size=10), (8, 24))

    def draw_doors(self, surface: pygame.Surface, cam_x: int) -> None:
        for door in self.doors:
            sprite = assets.frames("prop_door", DOOR_SIZE, 2, (110, 80, 50), "drzwi")[0]
            surface.blit(sprite, (door.x - cam_x, FLOOR_Y - DOOR_SIZE[1]))
