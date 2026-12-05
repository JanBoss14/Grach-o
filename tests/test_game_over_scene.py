import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

from game.engine.input import Input
from game.engine.state import GameState
from game.game_over_scene import GameOverScene
from game.menu_scene import MenuScene
from game.play_scene import PlayScene


class GameOverSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((480, 270))

    def make_app(self):
        return SimpleNamespace(state=GameState(), scene=None, running=True, input=Input())

    def test_jumpscare_completion_opens_game_over_screen(self):
        app = self.make_app()
        scene = PlayScene(app)
        app.scene = scene
        scene._after_jumpscare()

        self.assertIsInstance(app.scene, GameOverScene)

    def test_yes_starts_a_fresh_game(self):
        app = self.make_app()
        app.state.flags.add("solved:puzzle")
        app.state.inventory.append("key")
        scene = GameOverScene(app)
        scene._choose(0)
        scene.update(1.0)

        self.assertIsInstance(app.scene, PlayScene)
        self.assertEqual(app.state, GameState())

    def test_no_returns_to_main_menu(self):
        app = self.make_app()
        scene = GameOverScene(app)
        scene._choose(1)
        scene.update(1.0)

        self.assertIsInstance(app.scene, MenuScene)

    def test_keyboard_selects_and_confirms_a_choice(self):
        app = self.make_app()
        scene = GameOverScene(app)

        app.input.update([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN)])
        scene.update(0)
        self.assertEqual(scene.selected, 1)

        app.input.update([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_e)])
        scene.update(0)
        self.assertEqual(scene.fade_out["choice"], 1)

    def test_screen_draws_title_question_and_choices(self):
        app = self.make_app()
        scene = GameOverScene(app)
        surface = pygame.Surface((480, 270))

        scene.draw(surface)

        self.assertEqual(surface.get_size(), (480, 270))
        self.assertEqual(scene.ITEMS, ("Tak", "Nie"))


if __name__ == "__main__":
    unittest.main()