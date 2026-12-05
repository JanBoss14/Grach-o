import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame

from game.engine import assets
from game.engine.config import HEIGHT, WIDTH
from game.engine.state import GameState
from game.ui.notebook import Notebook
from game.world.loader import load_content, load_rooms


class TrackingFont:
    def __init__(self):
        self.rendered = []
        self.antialias_flags = []

    def size(self, text):
        return len(text) * 4, 8

    def get_linesize(self):
        return 10

    def render(self, text, antialias, color):
        self.rendered.append((text, color))
        self.antialias_flags.append(antialias)
        return pygame.Surface((max(1, len(text) * 4), 8), pygame.SRCALPHA)


class RecordingSurface:
    def __init__(self):
        self.blits = []

    def blit(self, source, destination):
        self.blits.append(pygame.Rect(destination, source.get_size()))


class NotePresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_cabinet_note_uses_the_provided_paper_sprite(self):
        room = load_rooms()["mieszkanie"]
        note = next(obj for obj in room.objects if obj.id == "n01")

        self.assertEqual(note.sprite, "kartka_na_stole_oddalona")
        self.assertEqual(note.size, (16, 9))
        self.assertTrue(assets.exists(note.sprite))

    def test_cabinet_note_lies_on_the_nightstand_until_pickup(self):
        room = load_rooms()["mieszkanie"]
        surface = RecordingSurface()
        with patch("game.world.room.assets.frames", wraps=assets.frames) as frames:
            with patch(
                "game.world.room.pygame.transform.rotate", wraps=pygame.transform.rotate
            ) as rotate:
                room.draw_objects(surface, 0, set())

        drawn_sprites = [call.args[0] for call in frames.call_args_list]
        self.assertIn("kartka_na_stole_oddalona", drawn_sprites)
        rotate.assert_not_called()
        self.assertEqual(surface.blits[0], pygame.Rect(142, 177, 16, 9))

        taken_surface = RecordingSurface()
        room.draw_objects(taken_surface, 0, {"taken:n01"})
        self.assertFalse(any(rect == pygame.Rect(142, 177, 16, 9) for rect in taken_surface.blits))

    def test_notebook_uses_paper_image_when_inspecting_the_collected_note(self):
        content = load_content()
        notebook = Notebook(content)
        state = GameState()
        state.notes.add("n01")
        surface = pygame.Surface((WIDTH, HEIGHT))
        with patch("game.ui.notebook.assets.image", wraps=assets.image) as image:
            notebook.draw(surface, state)
            image.assert_not_called()

            notebook.show(state, "n01")
            notebook.draw(surface, state)

        self.assertEqual(image.call_args.args[0], "kartka_na_stole")

    def test_notebook_contains_only_collected_notes_not_inventory_items(self):
        content = load_content()
        notebook = Notebook(content)
        state = GameState(inventory=["flashlight", "battery"], notes={"n01", "flashlight"})

        self.assertEqual(notebook._ids(state), ["n01"])

    def test_cabinet_note_text_uses_the_handwriting_font(self):
        font = TrackingFont()
        content = load_content()
        with patch("game.ui.notebook.pygame.font.SysFont", return_value=font):
            notebook = Notebook(content)

        state = GameState()
        state.notes.add("n01")
        notebook.open = True
        notebook.draw(pygame.Surface((WIDTH, HEIGHT)), state)

        rendered_text = "".join(text for text, _color in font.rendered)
        self.assertNotIn(content.notes["n01"]["title"], rendered_text)
        self.assertIn("Nie mogłam", rendered_text)
        self.assertGreater(len(font.rendered), 1)
        self.assertTrue(all(color == (112, 20, 26) for _text, color in font.rendered))
        self.assertTrue(all(not antialias for antialias in font.antialias_flags))

    def test_cabinet_note_preserves_paper_ratio_and_centers_tilted_text_in_lower_section(self):
        content = load_content()
        font = TrackingFont()
        with patch("game.ui.notebook.pygame.font.SysFont", return_value=font):
            notebook = Notebook(content)

        state = GameState()
        state.notes.add("n01")
        notebook.open = True
        surface = RecordingSurface()
        paper_sizes = []

        def image(name, size, *_args):
            if name == "kartka_na_stole":
                paper_sizes.append(size)
            return pygame.Surface(size, pygame.SRCALPHA)

        with patch("game.ui.notebook.assets.image", side_effect=image), patch(
            "game.ui.notebook.pygame.transform.rotate", wraps=pygame.transform.rotate
        ) as rotate:
            notebook.draw(surface, state)

        self.assertAlmostEqual(paper_sizes[0][0] / paper_sizes[0][1], 0.8, places=2)
        paper_rect = surface.blits[0]
        self.assertTrue(all(paper_rect.contains(text_rect) for text_rect in surface.blits[1:]))
        note_text_rect = surface.blits[1]
        divider_y = paper_rect.top + paper_rect.height // 2
        self.assertGreater(note_text_rect.centery, divider_y)
        self.assertAlmostEqual(note_text_rect.centerx, paper_rect.centerx, delta=3)
        self.assertEqual(rotate.call_args.args[0].get_width(), paper_rect.width - 80)
        self.assertAlmostEqual(
            note_text_rect.centery, paper_rect.top + paper_rect.height // 2 + 10, delta=3
        )
        rotate.assert_called_once()
        self.assertEqual(rotate.call_args.args[1], -4)
        self.assertGreaterEqual(surface.blits[-1].top, divider_y)


if __name__ == "__main__":
    unittest.main()