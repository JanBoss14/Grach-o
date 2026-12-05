import unittest
from unittest.mock import patch

import pygame

from game.world.loader import load_rooms


class RecordingSurface:
    def __init__(self):
        self.blits = []

    def blit(self, source, destination):
        self.blits.append(pygame.Rect(destination, source.get_size()))


class PralniaForegroundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_basket_overlay_matches_background_position_with_camera_offset(self):
        room = load_rooms()["pralnia"]
        basket = next(obj for obj in room.objects if obj.id == "kosz_pralnia")
        surface = RecordingSurface()
        camera_x = 120
        sprite = pygame.Surface(basket.size, pygame.SRCALPHA)

        with patch("game.world.room.assets.image", return_value=sprite) as image:
            room.draw_foreground(surface, camera_x)

        image.assert_called_once_with("kosz_na_pranie_layred_nad_gracza", basket.size)
        self.assertEqual(
            surface.blits,
            [pygame.Rect(basket.rect.x - camera_x, basket.rect.y, *basket.size)],
        )


if __name__ == "__main__":
    unittest.main()