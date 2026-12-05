import unittest
from unittest.mock import patch

import pygame

from game.engine import assets
from game.mechanics.player import Player


class RecordingSurface:
    def __init__(self):
        self.blits = []

    def blit(self, source, destination):
        self.blits.append((source, destination))


class FlashlightAnimationTests(unittest.TestCase):
    def test_player_uses_flashlight_animation_while_flashlight_is_on(self):
        player = Player()
        player.anim = 0.5
        player.moving = True
        frames = [pygame.Surface(player.cell, pygame.SRCALPHA) for _ in range(6)]
        surface = RecordingSurface()

        with patch("game.mechanics.player.assets.exists", return_value=True):
            with patch("game.mechanics.player.assets.component_frames", return_value=frames) as load_frames:
                player.draw(surface, 12, flashlight_active=True)

        load_frames.assert_called_once_with("animacja_latarka", player.cell, 6)
        self.assertIs(surface.blits[0][0], frames[4])
        self.assertEqual(surface.blits[0][1], (player.rect.x - 12, player.rect.y))

    def test_player_keeps_regular_animation_when_flashlight_is_off(self):
        player = Player()
        player.moving = True
        frames = [pygame.Surface(player.cell, pygame.SRCALPHA) for _ in range(8)]
        surface = RecordingSurface()

        with patch("game.mechanics.player.assets.frames", return_value=frames) as load_frames:
            player.draw(surface, 0)

        self.assertEqual(load_frames.call_args.args[0], "player")
        self.assertIs(surface.blits[0][0], frames[2])

    def test_player_uses_matching_standing_pose_when_not_moving(self):
        for flashlight_active, expected_frame in ((False, 0), (True, 1)):
            with self.subTest(flashlight_active=flashlight_active):
                player = Player()
                frames = [pygame.Surface(player.cell, pygame.SRCALPHA) for _ in range(2)]
                surface = RecordingSurface()

                with patch("game.mechanics.player.assets.exists", return_value=True):
                    with patch(
                        "game.mechanics.player.assets.component_frames", return_value=frames
                    ) as load_frames:
                        player.draw(surface, 0, flashlight_active)

                load_frames.assert_called_once_with("stanie_latarka,bez", player.cell, 2)
                self.assertIs(surface.blits[0][0], frames[expected_frame])

    def test_flashlight_sprite_components_are_trimmed_and_bottom_aligned(self):
        cell = (47, 102)
        with patch("game.engine.assets._cache", {}):
            frames = assets.component_frames("animacja_latarka", cell, 6)

        self.assertEqual(len(frames), 6)
        for frame in frames:
            self.assertEqual(frame.get_size(), cell)
            bounds = frame.get_bounding_rect()
            self.assertGreater(bounds.height, 90)
            self.assertEqual(bounds.bottom, cell[1])

    def test_standing_pose_image_contains_two_separate_poses(self):
        cell = (47, 102)
        with patch("game.engine.assets._cache", {}):
            frames = assets.component_frames("stanie_latarka,bez", cell, 2)

        self.assertEqual(len(frames), 2)
        for frame in frames:
            self.assertEqual(frame.get_size(), cell)
            bounds = frame.get_bounding_rect()
            self.assertGreater(bounds.width, 20)
            self.assertLess(bounds.width, cell[0])
            self.assertEqual(bounds.bottom, cell[1])


if __name__ == "__main__":
    unittest.main()