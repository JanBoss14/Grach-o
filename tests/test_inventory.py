import unittest
from unittest.mock import patch

import pygame

from game.engine.app import App
from game.engine.events import EventBus
from game.engine.input import Input
from game.engine.state import GameState
from game.play_scene import PlayScene
from game.ui.inventory import InventoryPanel
from game.world.interactions import interact
from game.world.loader import load_content, load_rooms


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.font.init()

    def setUp(self):
        self.content = load_content()

    def test_i_key_is_bound_to_inventory(self):
        game_input = Input()
        game_input.update([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_i)])

        self.assertTrue(game_input.pressed("inventory"))

    def test_battery_pickup_is_counted_and_still_recharges_flashlight(self):
        rooms = load_rooms(self.content)
        closet = next(obj for obj in rooms["mieszkanie"].objects if obj.id == "szafa_mieszkanie")
        state = GameState(battery=10)
        bus = EventBus()

        interact(closet, state, bus, self.content)
        interact(closet, state, bus, self.content)

        self.assertEqual(state.counters["batteries_collected"], 1)
        self.assertGreater(state.battery, 10)

    def test_panel_shows_collected_items_and_icons_but_not_notes(self):
        state = GameState(
            inventory=["flashlight", "key_cellar", "key_7", "fuse_a", "fuse_b", "fuse_c", "n01"],
            notes={"n01"},
            counters={"batteries_collected": 2},
        )
        panel = InventoryPanel(self.content)
        panel.open = True
        surface = pygame.Surface((480, 270))
        image_calls = []

        def fake_image(name, size, *_args, **_kwargs):
            image_calls.append(name)
            return pygame.Surface(size, pygame.SRCALPHA)

        with patch("game.ui.inventory.assets.image", side_effect=fake_image):
            panel.draw(surface, state)

        self.assertEqual(
            panel.items(state),
            [
                ("flashlight", 1),
                ("key_cellar", 1),
                ("key_7", 1),
                ("fuse_a", 1),
                ("fuse_b", 1),
                ("fuse_c", 1),
                ("battery", 2),
            ],
        )
        self.assertIn("plecak_ekwipunek", image_calls)
        self.assertIn("item_battery", image_calls)
        self.assertIn("item_flashlight", image_calls)
        self.assertIn("klucz_piwnica", image_calls)
        self.assertIn("item_fuse_a", image_calls)
        self.assertNotIn("item_note", image_calls)

    def test_cellar_key_is_shown_with_its_graphic_in_open_neighbor_closet(self):
        room = load_rooms(self.content)["sasiadka"]
        surface = pygame.Surface((480, 270))
        frame = pygame.Surface((108, 140), pygame.SRCALPHA)
        key_icon = pygame.Surface((12, 12), pygame.SRCALPHA)

        with patch("game.world.room.assets.frames", return_value=[frame] * 8):
            with patch("game.world.room.assets.image", return_value=key_icon) as image:
                room.draw_objects(
                    surface,
                    0,
                    set(),
                    anim={"szafa_sasiadka": 7},
                )

        image.assert_called_once_with("klucz_piwnica", (24, 12))

    def test_i_opens_and_closes_inventory_without_moving_player(self):
        app = App()
        scene = PlayScene(app)
        app.input.update([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_i)])
        scene.update(1 / 60)
        self.assertTrue(scene.inventory_panel.open)
        app.state.inventory.append("flashlight")
        app.state.battery = 40
        app.input.update([])
        scene.ghost.wait = 0
        scene.ghost.cooldown = 0
        scene.update(1 / 60)
        scene.flashlight.on = True
        scene.update(1 / 60)
        self.assertLess(app.state.battery, 40)
        self.assertTrue(scene.ghost.active)

        app.input.update([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_i)])
        scene.update(1 / 60)
        self.assertFalse(scene.inventory_panel.open)


if __name__ == "__main__":
    unittest.main()