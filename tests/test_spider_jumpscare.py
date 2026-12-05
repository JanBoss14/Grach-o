import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

from game.engine import assets
from game.engine.events import EventBus
from game.engine.input import Input
from game.engine.state import GameState
from game.mechanics.spider import SpiderJumpscare
from game.play_scene import PlayScene


class RecordingSurface:
    def __init__(self):
        self.fills = []
        self.blits = []

    def fill(self, color):
        self.fills.append(color)

    def blit(self, source, destination):
        self.blits.append((source, destination))


class SpiderJumpscareTests(unittest.TestCase):
    def setUp(self):
        pygame.font.init()

    def test_spider_sheet_yields_eight_frames_that_grow_toward_the_right(self):
        with patch("game.engine.assets._cache", {}):
            frames = assets.component_images("pajak_animacja", 100)

        self.assertEqual(len(frames), 8)
        heights = [frame.get_height() for frame in frames]
        self.assertEqual(heights, sorted(heights))

    def test_animation_grows_to_fill_the_screen_and_ends(self):
        scare = SpiderJumpscare()
        largest = scare.frames[-1]
        self.assertGreaterEqual(largest.get_width(), 480)
        self.assertGreaterEqual(largest.get_height(), 270)

        scare.update(0.17)
        self.assertEqual(scare.frame_index, 6)
        self.assertFalse(scare.finished)
        surface = RecordingSurface()
        scare.draw(surface)

        self.assertEqual(surface.fills, [])
        self.assertIs(surface.blits[0][0], scare.frames[6])
        self.assertEqual(surface.blits[0][1].center, (240, 135))

        scare.update(0.01)
        self.assertEqual(scare.frame_index, len(scare.frames) - 1)
        scare.update(0.05)
        self.assertEqual(scare.frame_index, len(scare.frames) - 1)
        self.assertFalse(scare.finished)

        scare.update(0.07)
        self.assertTrue(scare.finished)

    def test_spider_jumpscare_runs_only_on_first_open_of_neighbors_wardrobe(self):
        app = SimpleNamespace(state=GameState(), bus=EventBus(), input=Input())
        scene = PlayScene(app)
        scene.room = scene.rooms["sasiadka"]
        app.state.room = "sasiadka"
        wardrobe = next(obj for obj in scene.room.objects if obj.id == "szafa_sasiadka")

        scene._use_object(wardrobe)
        first_scare = scene.spider_scare
        self.assertIsInstance(first_scare, SpiderJumpscare)
        self.assertIn("opened:szafa_sasiadka", app.state.flags)

        scene._use_object(wardrobe)
        self.assertIs(scene.spider_scare, first_scare)
        self.assertIn("key_cellar", app.state.inventory)

    def test_hero_reaction_is_shown_after_spider_scare(self):
        app = SimpleNamespace(state=GameState(), bus=EventBus(), input=Input())
        scene = PlayScene(app)
        scene.room = scene.rooms["sasiadka"]
        app.state.room = "sasiadka"
        wardrobe = next(obj for obj in scene.room.objects if obj.id == "szafa_sasiadka")

        scene._use_object(wardrobe)
        self.assertFalse(scene.dialogue.active)
        scene.update(SpiderJumpscare.DURATION)

        self.assertIsNone(scene.spider_scare)
        self.assertEqual(scene.dialogue.pages, [[scene.content.texts["spider_reaction"]]])

    def test_cellar_task_popup_appears_at_game_start_not_after_ghost(self):
        app = SimpleNamespace(state=GameState(), bus=EventBus(), input=Input())
        scene = PlayScene(app)

        self.assertTrue(scene.task_popup.active)
        self.assertEqual(scene.task_popup.message, "Dostań się do piwnicy")

        scene.task_popup.active = False
        scene._after_jumpscare()

        self.assertFalse(scene.task_popup.active)

if __name__ == "__main__":
    unittest.main()