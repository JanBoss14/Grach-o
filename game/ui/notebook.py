import pygame

from ..engine import assets
from ..engine.config import HEIGHT, WIDTH
from ..engine.state import GameState
from ..world.loader import Content
from .textwrap import wrap_text

PANEL = pygame.Rect((WIDTH - 260) // 2, (HEIGHT - 180) // 2 - 10, 260, 180)
INK = (35, 28, 22)
NOTE_PAPER_SIZE = (208, 260)
ANNOUNCEMENT_PAPER_SIZE = (186, 260)


class Notebook:
    """Notatnik z zebranymi notatkami (Tab). Strony przełączane A/D."""

    def __init__(self, content: Content, note_sprites: dict[str, str]):
        self.content = content
        self.note_sprites = note_sprites
        self.open = False
        self.index = 0

    def _ids(self, state: GameState) -> list[str]:
        return sorted(note_id for note_id in state.notes if note_id in self.content.notes)

    def show(self, state: GameState, note_id: str | None = None) -> None:
        ids = self._ids(state)
        self.index = ids.index(note_id) if note_id in ids else max(0, len(ids) - 1)
        self.open = True

    def close(self) -> None:
        self.open = False

    def handle(self, inp, state: GameState) -> None:
        n = len(self._ids(state))
        if n:
            if inp.pressed("right"):
                self.index = (self.index + 1) % n
            if inp.pressed("left"):
                self.index = (self.index - 1) % n

    def draw(self, surface: pygame.Surface, state: GameState) -> None:
        if not self.open:
            return
        texts = self.content.texts
        ids = self._ids(state)
        note_id = ids[self.index] if ids else None
        announcement = note_id == "n03"
        note_sprite = self.note_sprites.get(note_id)
        if note_sprite and not announcement:
            paper_rect = pygame.Rect((0, 0), NOTE_PAPER_SIZE)
            paper_rect.center = (WIDTH // 2, HEIGHT // 2)
            surface.blit(assets.image(note_sprite, paper_rect.size), paper_rect.topleft)
        elif announcement:
            paper_rect = PANEL
            announcement_image = assets.image("03_ogloszenie_administracji", ANNOUNCEMENT_PAPER_SIZE)
            image_rect = announcement_image.get_rect(center=(WIDTH // 2, HEIGHT // 2))
            surface.blit(announcement_image, image_rect.topleft)
        else:
            paper_rect = PANEL
            surface.blit(assets.image("note_paper", PANEL.size, (205, 195, 150)), PANEL.topleft)
        if not ids:
            surface.blit(assets.text(texts["notebook_empty"], INK, 10, None), (PANEL.x + 12, PANEL.y + 14))
            return
        note = self.content.notes[note_id]
        if not note_sprite and not announcement:
            title = assets.text(note["title"], INK, 10, None)
            text_x = PANEL.x + 12
            surface.blit(title, (text_x, PANEL.y + 10))
            lines = wrap_text(note["text"], 10, PANEL.width - 24)
            for i, line in enumerate(lines):
                rendered_line = assets.text(line, INK, 10, None)
                surface.blit(rendered_line, (text_x, PANEL.y + 30 + i * 12))
        nav = assets.text(texts["notebook_nav"].format(i=self.index + 1, n=len(ids)), INK, 10, None)
        nav_y = HEIGHT - nav.get_height() - 2 if announcement else paper_rect.bottom - 18
        surface.blit(nav, (paper_rect.centerx - nav.get_width() // 2, nav_y))
