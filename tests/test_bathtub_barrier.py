import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

from game.engine.events import EventBus
from game.engine.input import Input
from game.engine.state import GameState
from game.mechanics.player import Player
from game.play_scene import BATHTUB_BARRIER_X, PlayScene


class TestApp:
    def __init__(self):
        self.state = GameState()
        self.bus = EventBus()
        self.input = Input()


class BathtubBarrierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_player_stops_at_bathtub_in_bathroom(self):
        app = TestApp()
        scene = PlayScene(app)
        scene.room = scene.rooms["lazienka"]
        app.state.room = "lazienka"
        scene.player.x = 250
        app.input.axis = lambda: -1
        scene._update_ghost = lambda _dt: None

        scene.update(1.0)

        self.assertEqual(BATHTUB_BARRIER_X, 160)
        self.assertGreaterEqual(scene.player.rect.left, BATHTUB_BARRIER_X)

    def test_player_has_no_bathtub_barrier_in_other_rooms(self):
        player = Player(x=250)
        player.height = 140

        player.update(1.0, -1, 584)

        self.assertEqual(player.x, 160)


if __name__ == "__main__":
    unittest.main()