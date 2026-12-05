import pygame

from ..engine import assets
from ..engine.config import WIDTH


class TaskPopup:
    WINDOW_SIZE = (240, 72)
    TOP_MARGIN = 0
    DURATION = 5.0
    FADE_DURATION = 0.8

    def __init__(self, message: str):
        self.window = assets.image("okno_zadania", self.WINDOW_SIZE, (45, 10, 10), "zadanie").copy()
        self.message = message
        self.text = assets.text(message, color=(255, 238, 230), size=10).copy()
        self.window_rect = self.window.get_rect(midtop=(WIDTH // 2, self.TOP_MARGIN))
        self.text_rect = self.text.get_rect(center=self.window_rect.center)
        self.elapsed = 0.0
        self.active = False

    def show(self, message: str | None = None) -> None:
        if message is not None and message != self.message:
            self.message = message
            self.text = assets.text(message, color=(255, 238, 230), size=10).copy()
            self.text_rect = self.text.get_rect(center=self.window_rect.center)
        self.elapsed = 0.0
        self.active = True

    def update(self, dt: float) -> None:
        if not self.active:
            return
        self.elapsed = min(self.DURATION + self.FADE_DURATION, self.elapsed + dt)
        if self.elapsed >= self.DURATION + self.FADE_DURATION:
            self.active = False

    def draw(self, surface: pygame.Surface) -> None:
        if not self.active:
            return
        if self.elapsed <= self.DURATION:
            alpha = 255
        else:
            fade_progress = (self.elapsed - self.DURATION) / self.FADE_DURATION
            alpha = round(255 * (1.0 - fade_progress))
        self.window.set_alpha(alpha)
        self.text.set_alpha(alpha)
        surface.blit(self.window, self.window_rect)
        surface.blit(self.text, self.text_rect)