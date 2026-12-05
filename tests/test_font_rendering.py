import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

from game.engine import assets


class RecordingFont:
    def __init__(self):
        self.antialias_flags = []
        self.rendered_text = []

    def size(self, text):
        return len(text) * 4, 10

    def render(self, text, antialias, _color):
        self.antialias_flags.append(antialias)
        self.rendered_text.append(text)
        return pygame.Surface((max(1, len(text) * 4), 10), pygame.SRCALPHA)


class FontRenderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_shared_text_renderer_disables_antialiasing(self):
        font = RecordingFont()
        with patch.object(assets, "_cache", {}), patch.object(assets, "font", return_value=font):
            assets.text("sharp-font-test", size=10)

        self.assertTrue(font.antialias_flags)
        self.assertTrue(all(not antialias for antialias in font.antialias_flags))

    def test_shared_text_renderer_separates_adjacent_letters(self):
        font = RecordingFont()
        with patch.object(assets, "_cache", {}), patch.object(assets, "font", return_value=font):
            rendered = assets.text("AB", size=10, outline=None)

        self.assertEqual(font.rendered_text, ["A", "B"])
        self.assertEqual(rendered.get_width(), 9)

    def test_wrapping_accounts_for_letter_spacing(self):
        from game.ui.textwrap import wrap_text

        font = RecordingFont()
        self.assertEqual(wrap_text("AB CD", 10, 21, font), ["AB", "CD"])


if __name__ == "__main__":
    unittest.main()