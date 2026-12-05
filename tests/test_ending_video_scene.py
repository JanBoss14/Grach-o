import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

from game.ending_video_scene import EndingVideoScene
from game.engine import assets
from game.engine.config import ASSETS_DIR
from game.engine.input import Input
from game.game_over_scene import GameOverScene


class FakeVideo:
    def __init__(self):
        self.frame = pygame.Surface((480, 270))
        self.finished = False
        self.closed = False

    def update(self, dt):
        self.finished = True

    def close(self):
        self.closed = True


class EndingVideoSceneTests(unittest.TestCase):
    def setUp(self):
        pygame.init()

    def make_app(self):
        return SimpleNamespace(input=Input(), scene=None)

    def test_ending_video_uses_final_movie_and_fills_screen(self):
        app = self.make_app()
        video = FakeVideo()
        with patch("game.ending_video_scene.assets.open_video", return_value=video) as open_video:
            scene = EndingVideoScene(app)

        open_video.assert_called_once_with("film_koncowy.mp4", (480, 270))
        surface = pygame.Surface((480, 270))
        scene.draw(surface)
        self.assertEqual(surface.get_size(), (480, 270))
        self.assertEqual(surface.get_at((0, 0)), video.frame.get_at((0, 0)))

    def test_movie_completion_opens_existing_game_over_choices(self):
        app = self.make_app()
        video = FakeVideo()
        with patch("game.ending_video_scene.assets.open_video", return_value=video):
            scene = EndingVideoScene(app)
        app.scene = scene

        scene.update(1 / 30)

        self.assertIsInstance(app.scene, GameOverScene)
        self.assertTrue(video.closed)

    def test_real_ending_movie_decodes_a_full_screen_frame(self):
        movie_path = ASSETS_DIR / "images" / "film_koncowy.mp4"
        if not movie_path.is_file():
            self.skipTest("ending movie asset is not available")

        video = assets.VideoPlayback(movie_path, (480, 270))
        try:
            self.assertFalse(video.finished)
            self.assertIsNotNone(video.frame)
            self.assertEqual(video.frame.get_size(), (480, 270))
            self.assertTrue(video._audio_started)
            self.assertIsNotNone(video._audio_channel)
        finally:
            video.close()


if __name__ == "__main__":
    unittest.main()