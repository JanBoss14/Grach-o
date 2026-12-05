"""Końcowy film po jumpscare przy drzwiach nr 7."""
import pygame

from .engine import assets
from .engine.config import HEIGHT, WIDTH
from .engine.scene import Scene


class EndingVideoScene(Scene):
    """Odtwarza film końcowy, a następnie otwiera ekran GAME OVER."""

    def __init__(self, app):
        super().__init__(app)
        self.video = assets.open_video("film_koncowy.mp4", (WIDTH, HEIGHT))
        self.skip_text = assets.text("[E] Pomiń", color=(155, 155, 155), size=9)

    def _finish(self) -> None:
        self.video.close()
        from .game_over_scene import GameOverScene

        self.app.scene = GameOverScene(self.app)

    def update(self, dt: float) -> None:
        if self.app.input.pressed("interact") or self.video.finished:
            self._finish()
            return
        self.video.update(dt)
        if self.video.finished:
            self._finish()

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((0, 0, 0))
        if self.video.frame:
            surface.blit(self.video.frame, (0, 0))
        skip_rect = self.skip_text.get_rect(bottomright=(WIDTH - 8, HEIGHT - 18))
        surface.blit(self.skip_text, skip_rect)

    def close(self) -> None:
        self.video.close()