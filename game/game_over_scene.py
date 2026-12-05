"""Ekran końca gry po złapaniu gracza przez zjawę."""
import math
import random

import pygame

from .engine import assets
from .engine.config import HEIGHT, WIDTH
from .engine.scene import Scene

UNSELECTED_OPTION_COLOR = (48, 37, 37)
SELECTED_OPTION_COLOR = (218, 180, 168)
BLOOD_COLOR = (150, 20, 20)
OPTION_START_Y = 169
OPTION_SPACING = 28
FADE_TIME = 0.6


class GameOverScene(Scene):
    """Pyta, czy rozpocząć nową grę, czy wrócić do menu."""

    OPTIONS = ("Tak", "Nie")

    def __init__(self, app):
        super().__init__(app)
        self.selected = 0
        self.time = 0.0
        self.fade_out = None
        self.mouse_prev = (False, (-1, -1))
        self.rng = random.Random(11)
        self.dust = [
            [self.rng.uniform(0, WIDTH), self.rng.uniform(0, HEIGHT), self.rng.uniform(2, 8)]
            for _ in range(32)
        ]
        self.background = pygame.Surface((WIDTH, HEIGHT))
        self.background.fill((0, 0, 0))
        self.glow = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for radius in range(150, 0, -6):
            alpha = int(10 * (1 - radius / 150))
            pygame.draw.ellipse(
                self.glow,
                (120, 20, 18, alpha),
                (WIDTH // 2 - radius * 1.4, HEIGHT // 2 - radius * 0.8, radius * 2.8, radius * 1.6),
            )

    def _option_rect(self, index: int) -> pygame.Rect:
        text = assets.text(self.OPTIONS[index], SELECTED_OPTION_COLOR, 14, None)
        return text.get_rect(center=(WIDTH // 2, OPTION_START_Y + index * OPTION_SPACING)).inflate(60, 10)

    def _choose(self, index: int) -> None:
        if self.fade_out is None:
            self.selected = index
            self.fade_out = {"time": 0.0, "choice": index}

    def _finish_choice(self) -> None:
        if self.fade_out["choice"] == 0:
            from .engine.state import GameState
            from .play_scene import PlayScene

            self.app.state = GameState()
            self.app.scene = PlayScene(self.app)
        else:
            from .menu_scene import MenuScene

            self.app.scene = MenuScene(self.app)

    def update(self, dt: float) -> None:
        self.time += dt
        for particle in self.dust:
            particle[1] -= particle[2] * dt
            if particle[1] < 0:
                particle[0], particle[1] = self.rng.uniform(0, WIDTH), HEIGHT

        if self.fade_out is not None:
            self.fade_out["time"] += dt
            if self.fade_out["time"] >= FADE_TIME:
                self._finish_choice()
            return

        inp = self.app.input
        if inp.pressed("up") or inp.pressed("down"):
            self.selected = 1 - self.selected
        confirm = inp.pressed("interact") or inp.pressed("puzzle_confirm")

        mouse_down = pygame.mouse.get_pressed()[0]
        mouse_pos = pygame.mouse.get_pos()
        clicked = mouse_down and not self.mouse_prev[0]
        moved = mouse_pos != self.mouse_prev[1]
        self.mouse_prev = (mouse_down, mouse_pos)
        if moved or clicked:
            for index in range(len(self.OPTIONS)):
                if self._option_rect(index).collidepoint(mouse_pos):
                    self.selected = index
                    if clicked:
                        self._choose(index)
        if confirm:
            self._choose(self.selected)

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.background, (0, 0))
        surface.blit(self.glow, (0, 0))
        for x, y, shade in self.dust:
            surface.set_at((int(x) % WIDTH, int(y) % HEIGHT), (int(shade), int(shade * 0.8), int(shade * 0.8)))

        flicker = 0.88 + 0.12 * math.sin(self.time * 7)
        title = assets.text("GAME OVER", (int(180 * flicker), 25, 25), 20, None)
        surface.blit(title, title.get_rect(center=(WIDTH // 2, 72)))
        question = assets.text("Czy chcesz zagrać ponownie?", (170, 150, 145), 11, None)
        surface.blit(question, question.get_rect(center=(WIDTH // 2, 126)))

        for index, label in enumerate(self.OPTIONS):
            selected = index == self.selected
            color = SELECTED_OPTION_COLOR if selected else UNSELECTED_OPTION_COLOR
            text = assets.text(label, color, 14, None)
            rect = text.get_rect(center=(WIDTH // 2, OPTION_START_Y + index * OPTION_SPACING))
            surface.blit(text, rect)
            if selected:
                pygame.draw.rect(surface, BLOOD_COLOR, (rect.left - 10, rect.bottom + 2, rect.width + 20, 1))

        hint = assets.text("W/S wybór   E lub Enter zatwierdź   mysz też działa", (35, 31, 31), 8, None)
        surface.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 14)))
        if self.fade_out is not None:
            overlay = pygame.Surface((WIDTH, HEIGHT))
            overlay.set_alpha(round(255 * min(1.0, self.fade_out["time"] / FADE_TIME)))
            surface.blit(overlay, (0, 0))