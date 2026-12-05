import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

from game.engine.events import EventBus
from game.engine.input import Input
from game.engine.state import GameState
from game.mechanics.puzzles import create_puzzle
from game.play_scene import PlayScene
from game.world.loader import load_content, load_rooms


class TestApp:
    def __init__(self):
        self.state = GameState()
        self.bus = EventBus()
        self.input = Input()


class FusePuzzleTests(unittest.TestCase):
    def setUp(self):
        pygame.font.init()
        self.content = load_content()
        self.data = self.content.puzzles["skrzynka_piwnica"]
        self.state = GameState(inventory=["fuse_a", "fuse_b", "fuse_c"])
        self.puzzle = create_puzzle("skrzynka_piwnica", self.data, self.state)
        self.input = Input()

    def press(self, digit):
        event = pygame.event.Event(pygame.KEYDOWN, key=getattr(pygame, f"K_{digit}"))
        self.input.update([event])
        self.puzzle.update(self.input, self.state)

    def test_correct_fuses_are_installed_in_order_and_power_is_restored(self):
        self.press(1)
        self.assertEqual(self.puzzle.progress, 1)
        self.assertNotIn("fuse_a", self.state.inventory)

        self.press(2)
        self.press(3)

        self.assertTrue(self.puzzle.solved)
        self.assertEqual(self.state.inventory, [])
        self.assertEqual(
            {flag for flag in self.state.flags if flag.startswith("fuse_installed:")},
            {"fuse_installed:fuse_a", "fuse_installed:fuse_b", "fuse_installed:fuse_c"},
        )

    def test_wrong_order_does_not_consume_a_fuse_or_advance(self):
        self.press(2)

        self.assertEqual(self.puzzle.progress, 0)
        self.assertIn("fuse_b", self.state.inventory)
        self.assertEqual(self.puzzle.feedback, self.data["failure"])

    def test_missing_fuse_is_reported_without_advancing(self):
        self.state.inventory.clear()
        self.press(1)

        self.assertEqual(self.puzzle.progress, 0)
        self.assertIn("czerwony", self.puzzle.feedback)

    def test_partial_installation_is_restored_when_reopening_panel(self):
        self.press(1)
        reopened = create_puzzle("skrzynka_piwnica", self.data, self.state)

        self.assertEqual(reopened.progress, 1)

    def test_fuses_are_in_bathroom_laundry_and_apartment(self):
        rooms = load_rooms(self.content)
        locations = {
            item: room.id
            for room in rooms.values()
            for obj in room.objects
            for item in (obj.item,)
            if item in {"fuse_a", "fuse_b", "fuse_c"}
        }

        self.assertEqual(locations, {"fuse_a": "lazienka", "fuse_b": "pralnia", "fuse_c": "mieszkanie"})

    def test_panel_completes_puzzle_and_door_requires_power_and_key(self):
        app = TestApp()
        scene = PlayScene(app)
        scene.room = scene.rooms["piwnica"]
        app.state.room = "piwnica"
        app.state.inventory.extend(("fuse_a", "fuse_b", "fuse_c"))
        panel = next(obj for obj in scene.room.objects if obj.id == "skrzynka_piwnica")
        scene._use_object(panel)

        for digit in (1, 2, 3):
            app.input.update([pygame.event.Event(pygame.KEYDOWN, key=getattr(pygame, f"K_{digit}"))])
            scene.update(0.01)

        self.assertIn("fuses_powered", app.state.flags)
        self.assertIn("solved:skrzynka_piwnica", app.state.flags)
        self.assertIsNone(scene.puzzle)

        door = next(door for door in scene.room.doors if door.to == "pokoj7")
        scene._use_door(door)
        self.assertIsNone(scene.transition)

        app.state.inventory.append("key_7")
        scene._use_door(door)
        self.assertIn(f"unlocked:piwnica:pokoj7", app.state.flags)

    def test_door_stays_closed_without_power_even_with_key(self):
        app = TestApp()
        scene = PlayScene(app)
        scene.room = scene.rooms["piwnica"]
        app.state.inventory.append("key_7")
        door = next(door for door in scene.room.doors if door.to == "pokoj7")

        scene._use_door(door)

        self.assertIsNone(scene.transition)
        self.assertNotIn("unlocked:piwnica:pokoj7", app.state.flags)

    def test_opening_door_7_triggers_jumpscare_without_entering_room(self):
        app = TestApp()
        scene = PlayScene(app)
        scene.room = scene.rooms["piwnica"]
        app.state.room = "piwnica"
        app.state.flags.update({"fuses_powered", "unlocked:piwnica:pokoj7"})
        door = next(door for door in scene.room.doors if door.to == "pokoj7")
        opened_events = []
        app.bus.on("door7_opened", lambda **event: opened_events.append(event))
        scene._use_door(door)

        with patch("game.play_scene.Jumpscare") as create_jumpscare:
            for _ in range(10):
                scene.update(0.1)
                if scene.jumpscare:
                    break

        self.assertEqual(scene.room.id, "piwnica")
        self.assertEqual(app.state.room, "piwnica")
        self.assertEqual(scene.door_pos["piwnica>pokoj7"], 7.0)
        self.assertIs(scene.jumpscare, create_jumpscare.return_value)
        self.assertEqual(opened_events, [{"room": "piwnica"}])


if __name__ == "__main__":
    unittest.main()