import unittest
from types import SimpleNamespace

from game.engine.state import GameState
from game.ui.hud import get_control_hints
from game.world.loader import load_content


class HudControlHintTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()