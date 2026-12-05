import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

from game.engine import assets
from game.engine.events import EventBus
from game.engine.input import Input
from game.engine.state import GameState
from game.mechanics.puzzles import CodePuzzle
from game.play_scene import PlayScene
from game.world.loader import load_content, load_rooms


class TestApp:
    def __init__(self):
        self.state = GameState()
        self.bus = EventBus()
        self.input = Input()


class CodePuzzleTests(unittest.TestCase):
    def setUp(self):
        self.content = load_content()
        self.puzzle = CodePuzzle("skrzynia_piwnica", self.content.puzzles["skrzynia_piwnica"])
        self.input = Input()

    def press(self, *keys):
        events = [pygame.event.Event(pygame.KEYDOWN, key=key) for key in keys]
        self.input.update(events)
        self.puzzle.update(self.input)

    def test_correct_code_solves_lock(self):
        self.press(pygame.K_1)
        self.press(pygame.K_7)
        self.press(pygame.K_0)
        self.press(pygame.K_4, pygame.K_RETURN)

        self.assertTrue(self.puzzle.solved)

    def test_incorrect_code_is_rejected_and_cleared(self):
        for key in (pygame.K_0, pygame.K_0, pygame.K_0, pygame.K_0):
            self.press(key)
        self.press(pygame.K_RETURN)

        self.assertFalse(self.puzzle.solved)
        self.assertEqual(self.puzzle.entered, "")
        self.assertEqual(self.puzzle.feedback, self.content.puzzles["skrzynia_piwnica"]["failure"])

    def test_puzzle_is_connected_to_basement_chest(self):
        rooms = load_rooms(self.content)
        basement_objects = {obj.id: obj for obj in rooms["piwnica"].objects}

        self.assertIn("skrzynia_piwnica", basement_objects)
        self.assertEqual(basement_objects["skrzynia_piwnica"].type, "container")

    def test_ghost_keeps_moving_while_code_puzzle_is_open(self):
        pygame.font.init()
        app = TestApp()
        scene = PlayScene(app)
        scene.room = scene.rooms["piwnica"]
        app.state.room = "piwnica"
        chest = next(obj for obj in scene.room.objects if obj.id == "skrzynia_piwnica")
        scene._use_object(chest)
        scene.ghost.wait = 0
        scene.ghost.cooldown = 0

        app.input.update([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1)])
        scene.update(0.01)
        ghost_x = scene.ghost.x
        app.input.update([])
        scene.update(0.1)

        self.assertTrue(scene.ghost.active)
        self.assertNotEqual(scene.ghost.x, ghost_x)

    def test_solving_scene_puzzle_opens_chest_and_gives_key_7(self):
        pygame.font.init()
        app = TestApp()
        scene = PlayScene(app)
        scene.room = scene.rooms["piwnica"]
        app.state.room = "piwnica"
        scene.player.x = 600
        scene._update_camera()
        chest = next(obj for obj in scene.room.objects if obj.id == "skrzynia_piwnica")
        scene._use_object(chest)

        for key in (pygame.K_1, pygame.K_7, pygame.K_0, pygame.K_4):
            app.input.update([pygame.event.Event(pygame.KEYDOWN, key=key)])
            scene.update(0.01)
        app.input.update([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)])
        scene.update(0.01)

        self.assertIn("solved:skrzynia_piwnica", app.state.flags)
        self.assertIn("key_7", app.state.inventory)
        self.assertIsNone(scene.puzzle)
        surface = pygame.Surface((480, 270))
        scene.draw(surface)
        self.assertEqual(surface.get_size(), (480, 270))

    def test_app_draws_a_startup_frame(self):
        from game.engine.app import App

        app = App()
        app.scene = PlayScene(app)
        try:
            app.tick(0.01)
        finally:
            pygame.quit()
            assets.reload()


if __name__ == "__main__":
    unittest.main()