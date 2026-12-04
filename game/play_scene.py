"""Główna scena rozgrywki. Plik współdzielony A i B: zmiany w nim zgłaszajcie na czacie, żeby uniknąć konfliktów."""
import pygame

from .engine import assets
from .engine.config import HEIGHT, START_ROOM, START_SPAWN, WIDTH
from .engine.scene import Scene
from .mechanics.player import Player
from .world.loader import load_rooms

FADE_TIME = 0.25
INTERACT_REACH = 12  # o ile pikseli poza drzwi można stać, żeby ich użyć


class PlayScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.rooms = load_rooms()
        self.room = self.rooms[START_ROOM]
        self.app.state.room = self.room.id
        self.player = Player(self.room.spawns[START_SPAWN])
        self.cam_x = 0
        self.fade = 0.0
        self.transition = None  # {"phase": "out"|"in", "door": Door}
        self._update_camera()

    def _update_camera(self) -> None:
        self.cam_x = int(max(0, min(self.room.width - WIDTH, self.player.x - WIDTH / 2)))

    def _door_in_reach(self):
        zone = self.player.rect.inflate(INTERACT_REACH * 2, 0)
        for door in self.room.doors:
            if zone.colliderect(door.rect):
                return door
        return None

    def _enter(self, door) -> None:
        self.room = self.rooms[door.to]
        self.app.state.room = self.room.id
        self.player.x = self.room.spawns[door.spawn]
        self._update_camera()
        self.app.bus.emit("room_entered", room=self.room.id)

    def update(self, dt: float) -> None:
        inp = self.app.input
        if self.transition:
            if self.transition["phase"] == "out":
                self.fade = min(1.0, self.fade + dt / FADE_TIME)
                if self.fade >= 1.0:
                    self._enter(self.transition["door"])
                    self.transition["phase"] = "in"
            else:
                self.fade = max(0.0, self.fade - dt / FADE_TIME)
                if self.fade <= 0.0:
                    self.transition = None
            return

        self.player.update(dt, inp.axis(), self.room.width)
        self._update_camera()
        door = self._door_in_reach()
        if door and inp.pressed("interact"):
            self.transition = {"phase": "out", "door": door}

    def draw(self, surface: pygame.Surface) -> None:
        self.room.draw_background(surface, self.cam_x)
        self.room.draw_doors(surface, self.cam_x)
        self.player.draw(surface, self.cam_x)

        door = None if self.transition else self._door_in_reach()
        if door:
            label = assets.text(f"[E] {door.label}", size=10)
            surface.blit(label, (door.rect.centerx - self.cam_x - label.get_width() // 2, door.rect.y - 12))

        surface.blit(assets.text(self.room.name, size=10), (6, 6))
        surface.blit(assets.text("A/D ruch, E interakcja, F5 odśwież grafiki, Esc wyjście", (150, 150, 150), 10), (6, HEIGHT - 14))

        if self.fade > 0:
            veil = pygame.Surface((WIDTH, HEIGHT))
            veil.set_alpha(int(255 * self.fade))
            surface.blit(veil, (0, 0))
