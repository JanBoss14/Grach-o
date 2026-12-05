import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from game.engine import assets
from game.engine.audio import AudioManager
from game.engine.config import ASSETS_DIR, DATA_DIR
from game.engine.events import EventBus


def make_scene(moving: bool, battery: float = 100.0):
    return SimpleNamespace(
        player=SimpleNamespace(moving=moving, hidden=False),
        room=SimpleNamespace(id="mieszkanie"),
        inventory_panel=SimpleNamespace(open=False),
        notebook=SimpleNamespace(open=False),
        transition=None,
        puzzle=None,
        dialogue=SimpleNamespace(active=False),
        jumpscare=None,
        spider_scare=None,
        app=SimpleNamespace(state=SimpleNamespace(battery=battery)),
    )


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.bus = EventBus()
        self.audio = AudioManager(self.bus)
        self.sound = Mock()

    def test_container_event_plays_its_mapped_sound(self):
        with patch("game.engine.audio.assets.sound", return_value=self.sound) as load_sound:
            self.bus.emit("container_opened", id="szafa_mieszkanie")

        load_sound.assert_called_once_with("wardrobe")
        self.sound.set_volume.assert_called_once_with(0.30)
        self.sound.play.assert_called_once_with()

    def test_door_opening_plays_location_specific_sound(self):
        with patch.object(self.audio, "play") as play:
            self.bus.emit("door_opening", id="piwnica")

        play.assert_called_once_with("door_metal")

    def test_radio_interaction_plays_the_radio_message(self):
        with patch.object(self.audio, "play") as play:
            self.bus.emit("radio_played", id="radio_mieszkanie")

        play.assert_called_once_with("radio_voice")

    def test_ghost_catching_the_player_plays_the_kill_jumpscare(self):
        with patch.object(self.audio, "play") as play:
            self.bus.emit("ghost_caught", room="mieszkanie")

        play.assert_called_once_with("jumpscare_when_killed")

    def test_opening_door_7_plays_the_kill_jumpscare(self):
        with patch.object(self.audio, "play") as play:
            self.bus.emit("door7_opened", room="piwnica")

        play.assert_called_once_with("jumpscare_when_killed")

    def test_ui_and_world_interactions_play_matching_sounds(self):
        with patch.object(self.audio, "play") as play:
            self.bus.emit("ui_move")
            self.bus.emit("ui_select")
            self.bus.emit("ui_tick")
            self.bus.emit("item_picked", id="klucz")
            self.bus.emit("item_picked", id="battery")
            self.bus.emit("note_picked", id="n01")
            self.bus.emit("examined", id="lustro")
            self.bus.emit("door_locked", id="piwnica")
            self.bus.emit("door_unlocked", id="piwnica")
            self.bus.emit("flashlight_toggled", on=True)
            self.bus.emit("flashlight_died")

        self.assertEqual(
            [call.args[0] for call in play.call_args_list],
            [
                "ui_move", "ui_select", "ui_tick", "pickup", "battery_swap",
                "paper", "metal_tap", "door_locked", "key_turn",
                "flashlight_click", "flashlight_die",
            ],
        )

    def test_unrequested_events_do_not_play_sounds(self):
        with patch.object(self.audio, "play") as play:
            self.bus.emit("ghost_spawned")
            self.bus.emit("puzzle_failed", id="skrzynka_piwnica")

        play.assert_not_called()

    def test_player_footsteps_use_the_room_surface(self):
        scene = make_scene(moving=True)
        self.audio._gameplay_active = True
        self.audio._steps_behind_timer = 10.0
        with patch.object(self.audio, "play") as play:
            self.audio.update(0.39, scene)

        play.assert_called_once_with("step")

        scene.room.id = "klatka"
        self.audio._step_timer = 0.0
        with patch.object(self.audio, "play") as play:
            self.audio.update(0.39, scene)

        play.assert_called_once_with("stairs")

    def test_steps_behind_play_after_their_timer_expires(self):
        scene = make_scene(moving=False)
        self.audio._gameplay_active = True
        self.audio._steps_behind_timer = 0.1
        with patch.object(self.audio, "play") as play, patch(
            "game.engine.audio.random.uniform", return_value=15.0
        ):
            self.audio.update(0.11, scene)

        play.assert_called_once_with("steps_behind")
        self.assertEqual(self.audio._steps_behind_timer, 15.0)

    def test_heartbeat_starts_when_battery_is_empty_and_stops_after_recharge(self):
        scene = make_scene(moving=False, battery=0)
        channel = Mock()
        with patch.object(self.audio, "play", return_value=channel) as play:
            self.audio.update(0.1, scene)
            self.audio.update(0.1, scene)

            play.assert_called_once_with("heartbeat")
            scene.app.state.battery = 20
            self.audio.update(0.1, scene)

        channel.fadeout.assert_called_once_with(350)

    def test_background_song_loops_during_gameplay_and_stops_outside_it(self):
        scene = make_scene(moving=False)
        with (
            patch("game.engine.audio.assets.load_music", return_value=True) as load_music,
            patch("game.engine.audio.pygame.mixer.music.set_volume") as set_volume,
            patch("game.engine.audio.pygame.mixer.music.play") as play_music,
            patch("game.engine.audio.pygame.mixer.music.fadeout") as fadeout,
        ):
            self.audio.update(0.1, scene)
            self.audio.update(0.1, scene)
            self.audio.update(0.1, SimpleNamespace())

        load_music.assert_called_once_with("song")
        set_volume.assert_called_once_with(0.14)
        play_music.assert_called_once_with(-1, fade_ms=1000)
        fadeout.assert_called_once_with(700)

    def test_audio_config_contains_only_requested_sound_cues(self):
        config = json.loads((DATA_DIR / "audio.json").read_text(encoding="utf-8"))
        self.assertEqual(
            {cue["file"] for cue in config["cues"].values()},
            {
                "door7_open", "door_creak", "door_metal", "door_open", "drawer",
                "heartbeat", "radio_voice", "stairs", "step", "steps_behind", "wardrobe",
                "ui_move", "ui_select", "ui_tick", "pickup", "battery_swap", "paper",
                "metal_tap", "door_locked", "key_turn", "flashlight_click", "flashlight_die",
                "jumpscare_when_killed",
            },
        )
        self.assertEqual(config["music"], {"file": "song", "volume": 0.14})
        self.assertEqual(config["ambience"], {})
        self.assertEqual(
            set(config["events"]),
            {
                "container_opened", "radio_played", "hide_started", "hide_ended",
                "door_opening", "ui_move", "ui_select", "ui_tick", "item_picked",
                "note_picked", "examined", "door_locked", "door_unlocked",
                "flashlight_toggled", "flashlight_died", "ghost_caught", "door7_opened",
            },
        )

    def test_legacy_room_events_do_not_play_sounds(self):
        with patch.object(self.audio, "play") as play:
            self.bus.emit("room_entered", room="sasiadka")
            self.bus.emit("room_entered", room="pokoj7")

        play.assert_not_called()

    def test_missing_audio_asset_is_silence(self):
        assets.reload()
        with patch("game.engine.assets.ASSETS_DIR", Path("missing_audio_assets")):
            self.assertIsNone(assets.sound("not_present"))

    def test_sound_loader_loads_mp3_assets(self):
        assets.reload()
        with patch("game.engine.assets.pygame.mixer.get_init", return_value=True), patch(
            "game.engine.assets.pygame.mixer.Sound", return_value=self.sound
        ) as load_sound:
            sound = assets.sound("jumpscare_when_killed")

        self.assertIs(sound, self.sound)
        load_sound.assert_called_once_with(
            str(ASSETS_DIR / "audio" / "jumpscare_when_killed.mp3")
        )
        assets.reload()

    def test_music_loader_loads_wav_assets(self):
        with patch("game.engine.assets.pygame.mixer.get_init", return_value=True), patch(
            "game.engine.assets.pygame.mixer.music.load"
        ) as load_music:
            self.assertTrue(assets.load_music("song"))

        load_music.assert_called_once_with(str(ASSETS_DIR / "audio" / "song.wav"))


if __name__ == "__main__":
    unittest.main()