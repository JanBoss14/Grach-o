import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

from game.engine.events import EventBus
from game.engine.state import GameState
from game.play_scene import PlayScene
from game.ui.task_popup import TaskPopup


class RecordingSurface:
    def __init__(self):
        self.blits = []

    def blit(self, image, destination):
        self.blits.append((image, destination))


class TaskPopupTests(unittest.TestCase):
    def setUp(self):
        pygame.font.init()

    def test_window_is_small_centered_at_the_top_and_text_is_centered_inside(self):
        popup = TaskPopup("Dostań się do piwnicy")
        popup.show()
        surface = RecordingSurface()

        popup.draw(surface)

        self.assertEqual(popup.window.get_size(), (240, 72))
        self.assertEqual(popup.window_rect.midtop, (240, 0))
        self.assertGreaterEqual(popup.window_rect.left, 120)
        self.assertLessEqual(popup.window_rect.right, 360)
        self.assertEqual(popup.text_rect.center, popup.window_rect.center)
        self.assertEqual(len(surface.blits), 2)

    def test_popup_fades_out_before_hiding(self):
        popup = TaskPopup("Dostań się do piwnicy")
        popup.show()
        surface = RecordingSurface()

        popup.update(popup.DURATION + popup.FADE_DURATION / 2)
        self.assertTrue(popup.active)
        popup.draw(surface)
        self.assertTrue(120 <= popup.window.get_alpha() <= 135)
        self.assertTrue(120 <= popup.text.get_alpha() <= 135)

        popup.update(popup.FADE_DURATION / 2)
        self.assertFalse(popup.active)
        previous_blit_count = len(surface.blits)
        popup.draw(surface)
        self.assertEqual(len(surface.blits), previous_blit_count)

    def test_entering_basement_shows_the_room_seven_goal(self):
        pygame.font.init()
        app = SimpleNamespace(state=GameState(), bus=EventBus())
        scene = PlayScene(app)
        scene.room = scene.rooms["pralnia"]
        door = next(door for door in scene.room.doors if door.to == "piwnica")

        scene._enter(door)

        self.assertEqual(scene.room.id, "piwnica")
        self.assertTrue(scene.task_popup.active)
        self.assertEqual(scene.task_popup.message, "Przejdź przez drzwi nr.7")
        self.assertEqual(scene.task_popup.elapsed, 0.0)


if __name__ == "__main__":
    unittest.main()