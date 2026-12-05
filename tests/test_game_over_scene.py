import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

from game.engine.input import Input
from game.engine.events import EventBus
from game.engine.state import GameState
from game.ending_video_scene import EndingVideoScene
from game.game_over_scene import GameOverScene
from game.menu_scene import MenuScene
from game.play_scene import PlayScene
from game.world.room import DOOR_FRAMES


class GameOverSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((480, 270))

    def make_app(self):
        return SimpleNamespace(state=GameState(), bus=EventBus(), scene=None, running=True, input=Input())

    def test_jumpscare_completion_opens_game_over_screen(self):
        app = self.make_app()
        scene = PlayScene(app)
        app.scene = scene
        scene._after_jumpscare()

        self.assertIsInstance(app.scene, GameOverScene)

    def test_final_jumpscare_opens_ending_video(self):
        app = self.make_app()
        scene = PlayScene(app)
        app.scene = scene
        scene.room = scene.rooms["piwnica"]
        door = next(door for door in scene.room.doors if door.to == "pokoj7")
        scene.transition = {"phase": "open", "door": door}
        scene.door_pos[scene._key(door)] = DOOR_FRAMES - 1

        scene.update(0.01)

        self.assertIsNotNone(scene.jumpscare)
        self.assertTrue(scene.final_jumpscare)

        scene._after_jumpscare()

        self.assertIsInstance(app.scene, EndingVideoScene)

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
        self.assertEqual(scene.OPTIONS, ("Tak", "Nie"))


if __name__ == "__main__":
    unittest.main()