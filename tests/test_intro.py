import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame

from game.engine import assets
from game.engine.config import ASSETS_DIR, HEIGHT, WIDTH
from game.engine.input import Input
from game.intro_scene import IntroScene


class FakeVideo:
    def __init__(self, finish_after_update=False):
        self.frame = pygame.Surface((480, 270))
        self.finished = False
        self.finish_after_update = finish_after_update
        self.closed = False

    def update(self, dt):
        if self.finish_after_update:
            self.finished = True

    def close(self):
        self.closed = True


class FakeGameScene:
    def __init__(self, app):
        self.app = app


class FakeApp:
    def __init__(self):
        self.input = Input()
        self.scene = None


class IntroSceneTests(unittest.TestCase):
    def setUp(self):
        pygame.init()

    def test_interact_key_skips_intro_and_closes_video(self):
        app = FakeApp()
        video = FakeVideo()
        with patch("game.intro_scene.assets.open_video", return_value=video):
            scene = IntroScene(app, FakeGameScene)
        app.scene = scene
        app.input.update([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_e)])

        scene.update(0.01)

        self.assertIsInstance(app.scene, FakeGameScene)
        self.assertTrue(video.closed)

    def test_video_end_starts_game_automatically(self):
        app = FakeApp()
        video = FakeVideo(finish_after_update=True)
        with patch("game.intro_scene.assets.open_video", return_value=video):
            scene = IntroScene(app, FakeGameScene)
        app.scene = scene
        app.input.update([])

        scene.update(0.01)

        self.assertIsInstance(app.scene, FakeGameScene)
        self.assertTrue(video.closed)

    def test_video_playback_starts_embedded_audio_and_stops_it_on_close(self):
        import imageio_ffmpeg

        video_path = ASSETS_DIR / "images" / "gamejam_wprowadzenie.mov"
        audio_channel = SimpleNamespace(stop=Mock())
        audio_sound = SimpleNamespace(play=Mock(return_value=audio_channel))
        with (
            patch.object(imageio_ffmpeg, "read_frames", return_value=iter([{"size": (1, 1), "fps": 30}])),
            patch.object(imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg.exe"),
            patch.object(assets.VideoPlayback, "_read_next", return_value=True),
            patch("game.engine.assets.subprocess.run", return_value=SimpleNamespace(stdout=b"wav")),
            patch("game.engine.assets.pygame.mixer.get_init", return_value=(44100, -16, 2)),
            patch("game.engine.assets.pygame.mixer.Sound", return_value=audio_sound) as create_sound,
            patch("game.engine.assets.pygame.mixer.music.load") as load_music,
            patch("game.engine.assets.pygame.mixer.music.play") as play_music,
            patch("game.engine.assets.pygame.mixer.music.stop") as stop_music,
        ):
            playback = assets.VideoPlayback(video_path, (WIDTH, HEIGHT))

            self.assertEqual(create_sound.call_args.args[0].getvalue(), b"wav")
            audio_sound.play.assert_called_once_with()
            load_music.assert_not_called()
            play_music.assert_not_called()

            playback.close()

            audio_channel.stop.assert_called_once_with()
            stop_music.assert_not_called()

    def test_intro_movie_audio_decodes_with_the_bundled_ffmpeg(self):
        video_path = ASSETS_DIR / "images" / "gamejam_wprowadzenie.mov"
        if not video_path.is_file():
            self.skipTest("intro movie asset is not available")

        playback = assets.VideoPlayback(video_path, (WIDTH, HEIGHT))
        try:
            self.assertTrue(playback._audio_started)
            self.assertIsNotNone(playback._audio_sound)
            self.assertIsNotNone(playback._audio_channel)
        finally:
            playback.close()


if __name__ == "__main__":
    unittest.main()