import pygame

from ..engine import assets
from ..engine.config import FLOOR_Y

CELL = (47, 102)  # wymiar bazowy (proporcje); faktyczna wysokość zależy od pokoju (Room.player_height)
ASPECT = 141 / 302  # szerokość/wysokość komórki w player.png
FRAME_COUNT = 8  # idle 2, walk 6 (patrz ASSETS.md)
WALK_FRAMES = 6
WALK_FPS = 8  # pełny cykl (dwa kroki) = ok. 68 px drogi przy SPEED 90
FLASHLIGHT_FRAME_COUNT = 6
STANDING_POSE_COUNT = 2
SPEED = 90  # px/s


class Player:
    def __init__(self, x: float = 100):
        self.x = x  # środek postaci
        self.facing = 1
        self.moving = False
        self.anim = 0.0
        self.hidden = False
        self.floor_y = FLOOR_Y  # ustawiane przez scenę wg pokoju
        self.height = CELL[1]  # ustawiane przez scenę wg pokoju (wysokość postaci w px)

    @property
    def cell(self) -> tuple[int, int]:
        return round(self.height * ASPECT), self.height

    def update(self, dt: float, axis: int, room_width: int, left_boundary: int | None = None) -> None:
        if self.hidden:
            self.moving = False
            return
        self.moving = axis != 0
        if self.moving:
            self.facing = axis
            self.x += axis * SPEED * dt
            self.anim += dt
        else:
            self.anim += dt * 0.25
        half = self.cell[0] // 2
        left_limit = max(half, left_boundary + half) if left_boundary is not None else half
        self.x = max(left_limit, min(room_width - half, self.x))

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x) - self.cell[0] // 2, self.floor_y - self.height, *self.cell)

    def draw(self, surface: pygame.Surface, cam_x: int, flashlight_active: bool = False) -> None:
        if self.hidden:
            return
        if not self.moving and assets.exists("stanie_latarka,bez"):
            frames = assets.component_frames("stanie_latarka,bez", self.cell, STANDING_POSE_COUNT)
            sprite = frames[1 if flashlight_active else 0]
        elif flashlight_active and assets.exists("animacja_latarka"):
            frames = assets.component_frames("animacja_latarka", self.cell, FLASHLIGHT_FRAME_COUNT)
            sprite = frames[int(self.anim * WALK_FPS) % FLASHLIGHT_FRAME_COUNT]
        else:
            frames = assets.frames("player", self.cell, FRAME_COUNT, (170, 60, 60), "ja")
            index = 2 + int(self.anim * WALK_FPS) % WALK_FRAMES if self.moving else int(self.anim * 2) % 2
            sprite = frames[index]
        if self.facing < 0:
            sprite = pygame.transform.flip(sprite, True, False)
        pos = (self.rect.x - cam_x, self.rect.y)
        surface.blit(sprite, pos)
        if not assets.exists("player"):  # znacznik kierunku na prostokącie zastępczym
            eye_x = pos[0] + (self.cell[0] - 8 if self.facing > 0 else 4)
            pygame.draw.rect(surface, (255, 255, 255), (eye_x, pos[1] + 10, 4, 4))
