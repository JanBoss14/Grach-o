import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pygame

from game.engine import assets
from game.engine.config import WIDTH
from game.engine.state import GameState
from game.ui.hud import draw_hud, get_control_hints
from game.world.loader import load_content


class RecordingSurface:
    def __init__(self):
        self.blits = []

    def blit(self, image, destination):
        self.blits.append(pygame.Rect(destination, image.get_size()))


class HudControlHintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.font.init()

    def setUp(self):
        self.texts = load_content().texts
        self.state = GameState()

    def test_only_movement_is_shown_without_contextual_actions(self):
        self.assertEqual(get_control_hints(self.texts, self.state, None), ["A/D ruch"])

    def test_flashlight_hint_appears_after_pickup(self):
        self.state.inventory.append("flashlight")

        self.assertIn("F latarka", get_control_hints(self.texts, self.state, None))

    def test_hide_hint_appears_only_near_a_hide_object(self):
        hide = SimpleNamespace(type="hide")
        other = SimpleNamespace(type="examine")

        self.assertNotIn("H Ukryj się", get_control_hints(self.texts, self.state, ("object", other)))
        self.assertIn("H Ukryj się", get_control_hints(self.texts, self.state, ("object", hide)))

    def test_exit_hide_and_notebook_hints_follow_game_state(self):
        hide = SimpleNamespace(type="hide")
        self.state.notes.add("n01")

        hints = get_control_hints(self.texts, self.state, ("object", hide), hiding=True)

        self.assertIn("H Wyjdź", hints)
        self.assertIn("Tab notatnik", hints)

    def test_empty_flashlight_battery_hides_toggle_hint(self):
        self.state.inventory.append("flashlight")
        self.state.battery = 0

        self.assertNotIn("F latarka", get_control_hints(self.texts, self.state, None))

    def test_notebook_icon_and_note_count_are_shown_in_top_right(self):
        content = load_content()
        self.state.notes.update(("n01", "n02"))
        surface = RecordingSurface()
        rendered_text = []

        with patch("game.ui.hud.assets.image", return_value=pygame.Surface((24, 24), pygame.SRCALPHA)) as image:
            with patch("game.ui.hud.assets.text", wraps=assets.text) as text:
                draw_hud(surface, self.state, content, "Pokój", [])
                rendered_text.extend(call.args[0] for call in text.call_args_list)

        image.assert_any_call("notatnik", (24, 24))
        self.assertIn("2/10", rendered_text)
        self.assertNotIn("Notatki: 2/10", rendered_text)
        self.assertIn(pygame.Rect(WIDTH - 30, 4, 24, 24), surface.blits)

    def test_long_object_prompt_stays_inside_screen_at_edges(self):
        from game.play_scene import PlayScene

        target = SimpleNamespace(type="hide", rect=pygame.Rect(0, 0, 20, 20))
        scene = object.__new__(PlayScene)
        scene.app = SimpleNamespace(state=self.state)
        scene.content = load_content()
        scene.player = SimpleNamespace(
            x=0,
            floor_y=0,
            height=0,
            facing=1,
            rect=pygame.Rect(0, 0, 10, 10),
            draw=lambda *_args: None,
        )
        scene.ghost = SimpleNamespace(
            draw=lambda *_args: None,
            draw_eyes=lambda *_args: None,
            danger=lambda *_args: 0,
        )
        scene.time = 0
        scene.room = SimpleNamespace(
            id="test_room",
            name="test room",
            floor_y=0,
            player_height=0,
            draw_background=lambda *_args: None,
            draw_doors=lambda *_args: None,
            draw_objects=lambda *_args: None,
            draw_foreground=lambda *_args: None,
        )
        scene.cam_x = 0
        scene.door_pos = {}
        scene.obj_pos = {}
        scene.transition = None
        scene.dialogue = SimpleNamespace(active=False, draw=lambda *_args: None)
        scene.notebook = SimpleNamespace(open=False, draw=lambda *_args: None)
        scene.inventory_panel = SimpleNamespace(open=False, draw=lambda *_args: None)
        scene.task_popup = SimpleNamespace(draw=lambda *_args: None)
        scene.puzzle = None
        scene.jumpscare = None
        scene.spider_scare = None
        scene.hiding_in = None
        scene.fade = 0
        scene.flashlight = SimpleNamespace(on=False)
        scene.corridor_flicker = scene.apartment_bulb_flicker = None
        scene._target = lambda: ("object", target)
        scene._prompt = lambda _target: "[H] Ukryj się: " + "X" * 100

        for rect in (pygame.Rect(0, 0, 20, 20), pygame.Rect(460, 245, 20, 20)):
            target.rect = rect
            surface = RecordingSurface()
            with patch("game.play_scene.apply_lighting"), patch("game.play_scene.draw_hud"):
                scene.draw(surface)

            screen = pygame.Rect(0, 0, 480, 270)
            self.assertGreater(len(surface.blits), 1)
            self.assertTrue(all(screen.contains(blit) for blit in surface.blits))


if __name__ == "__main__":
    unittest.main()