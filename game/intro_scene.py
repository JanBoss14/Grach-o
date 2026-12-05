import pygame

from .engine import assets
from .engine.config import HEIGHT, WIDTH
from .engine.scene import Scene
from .play_scene import PlayScene


class IntroScene(Scene):
    def __init__(self, app, next_scene=PlayScene):
        super().__init__(app)
        self.next_scene = next_scene
        self.video = assets.open_video("gamejam_wprowadzenie.mov", (WIDTH, HEIGHT))
        self.skip_text = assets.text("[E] Pomiń", color=(155, 155, 155), size=9)

    def _start_game(self) -> None:
        self.video.close()
        self.app.scene = self.next_scene(self.app)

    def update(self, dt: float) -> None:
        if self.app.input.pressed("interact") or self.video.finished:
            self._start_game()
            return
        self.video.update(dt)
        if self.video.finished:
            self._start_game()

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((0, 0, 0))
        if self.video.frame:
            surface.blit(self.video.frame, (0, 0))
        pygame.draw.rect(surface, (0, 0, 0), (WIDTH - 120, 0, 120, 27))
        skip_rect = self.skip_text.get_rect(bottomright=(WIDTH - 8, HEIGHT - 18))
        surface.blit(self.skip_text, skip_rect)

    def close(self) -> None:
        self.video.close()