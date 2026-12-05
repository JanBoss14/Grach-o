import pygame

from . import assets
from .audio import AudioManager
from .config import FPS, HEIGHT, TITLE, WIDTH
from .events import EventBus
from .input import Input
from .state import GameState


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption(TITLE)
        # SCALED: logiczne 480x270, okno skalowane całkowitoliczbowo (nearest) do największego pasującego rozmiaru
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED | pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.state = GameState()
        self.bus = EventBus()
        self.audio = AudioManager(self.bus)
        self.input = Input()
        self.scene = None
        self.running = False

    def run(self, scene_class) -> None:
        self.scene = scene_class(self)
        self.running = True
        try:
            while self.running:
                self.tick(self.clock.tick(FPS) / 1000.0)
        finally:
            close = getattr(self.scene, "close", None)
            if close:
                close()
            self.audio.close()
            pygame.quit()

    def tick(self, dt: float) -> None:
        events = pygame.event.get()
        if any(e.type == pygame.QUIT for e in events):
            self.running = False
        self.input.update(events)
        if self.input.pressed("quit") and self.scene.on_escape():
            self.running = False
        if self.input.pressed("reload_assets"):
            assets.reload()
        self.scene.update(min(dt, 0.05))
        self.audio.update(min(dt, 0.05), self.scene)
        self.scene.draw(self.screen)
        pygame.display.flip()
