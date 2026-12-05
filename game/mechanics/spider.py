"""Pełnoekranowe wyskoczenie pająka przy pierwszym otwarciu szafy sąsiadki."""
import pygame

from ..engine import assets
from ..engine.config import HEIGHT, WIDTH

SPIDER_MIN_COMPONENT_AREA = 100


class SpiderJumpscare:
    POP_DURATION = 0.18
    HOLD_DURATION = 0.12
    DURATION = POP_DURATION + HOLD_DURATION

    def __init__(self):
        frames = assets.component_images("pajak_animacja", SPIDER_MIN_COMPONENT_AREA)
        if not frames:
            self.frames = [assets.image("pajak_animacja", (WIDTH, HEIGHT), (72, 12, 12), "pająk")]
        else:
            largest = max(frames, key=lambda frame: frame.get_width() * frame.get_height())
            scale = max(WIDTH / largest.get_width(), HEIGHT / largest.get_height())
            self.frames = [
                pygame.transform.scale(
                    frame,
                    (
                        max(1, round(frame.get_width() * scale)),
                        max(1, round(frame.get_height() * scale)),
                    ),
                )
                for frame in frames
            ]
        self.t = 0.0

    @property
    def frame_index(self) -> int:
        if self.t >= self.POP_DURATION:
            return len(self.frames) - 1
        progress = self.t / self.POP_DURATION
        return min(len(self.frames) - 1, int(progress * (len(self.frames) - 1)))

    @property
    def finished(self) -> bool:
        return self.t >= self.DURATION

    def update(self, dt: float) -> None:
        self.t = min(self.DURATION, self.t + dt)

    def draw(self, surface: pygame.Surface) -> None:
        frame = self.frames[self.frame_index]
        surface.blit(frame, frame.get_rect(center=(WIDTH // 2, HEIGHT // 2)))