import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

from game.engine.events import EventBus
from game.engine.state import GameState
from game.mechanics.flashlight import (
    BATTERY_DRAIN_PER_SECOND,
    CorridorFlicker,
    Flashlight,
    apply_lighting,
    flashlight_range,
)
from game.world.interactions import interact
from game.world.loader import load_content, load_rooms
from game.engine.app import App
from game.play_scene import PlayScene


class FlashlightTests(unittest.TestCase):
    def setUp(self):
        self.flashlight = Flashlight()
        self.state = GameState(battery=100)

    def test_flashlight_requires_pickup_and_drains_battery_when_on(self):
        self.assertFalse(self.flashlight.toggle(self.state))

        self.state.inventory.append("flashlight")
        self.assertTrue(self.flashlight.toggle(self.state))
        self.flashlight.update(2.0, self.state)

        self.assertAlmostEqual(self.state.battery, 100 - 2 * BATTERY_DRAIN_PER_SECOND)

    def test_empty_battery_turns_flashlight_off(self):
        self.state.inventory.append("flashlight")
        self.state.battery = 1
        self.flashlight.toggle(self.state)
        self.flashlight.update(2.0, self.state)

        self.assertEqual(self.state.battery, 0)
        self.assertFalse(self.flashlight.on)

    def test_low_battery_reduces_range_and_causes_flicker(self):
        self.state.inventory.append("flashlight")
        self.state.battery = 20
        self.flashlight.toggle(self.state)

        self.assertLess(flashlight_range(self.state.battery), flashlight_range(100))
        self.assertTrue(self.flashlight.beam_active(self.state))
        self.flashlight.update(0.5, self.state)
        self.assertFalse(self.flashlight.beam_active(self.state))

    def test_corridor_bulb_flickers_after_a_randomized_delay(self):
        with patch("game.mechanics.flashlight.random.uniform", return_value=5.0):
            flicker = CorridorFlicker()
            flicker.update(4.99)
            self.assertFalse(flicker.is_lit)
            flicker.update(0.02)
            self.assertTrue(flicker.is_lit)
            flicker.update(0.1)
            self.assertFalse(flicker.is_lit)

    def test_apartment_is_bright_and_corridor_is_dim(self):
        pygame.init()
        apartment = pygame.Surface((480, 270))
        corridor = pygame.Surface((480, 270))
        apartment.fill((255, 255, 255))
        corridor.fill((255, 255, 255))
        player = pygame.Rect(100, 160, 32, 56)
        flicker = CorridorFlicker()

        apply_lighting(apartment, "mieszkanie", player, 0, self.flashlight, self.state, flicker)
        apply_lighting(corridor, "klatka", player, 0, self.flashlight, self.state, flicker)

        self.assertEqual(apartment.get_at((10, 10)).r, 255)
        self.assertGreater(corridor.get_at((10, 10)).r, 0)
        self.assertLess(corridor.get_at((10, 10)).r, 255)

    def test_flashlight_cone_reveals_dark_corridor(self):
        pygame.init()
        surface = pygame.Surface((480, 270))
        surface.fill((255, 255, 255))
        player = pygame.Rect(100, 160, 32, 56)
        self.state.inventory.append("flashlight")
        self.flashlight.toggle(self.state)

        apply_lighting(surface, "klatka", player, 0, self.flashlight, self.state, CorridorFlicker())

        self.assertGreater(surface.get_at((220, 178)).r, 240)
        self.assertLess(surface.get_at((20, 20)).r, 120)

    def test_flashlight_cone_fades_at_the_sides_and_tip(self):
        pygame.init()
        surface = pygame.Surface((480, 270))
        surface.fill((255, 255, 255))
        player = pygame.Rect(100, 160, 32, 56)
        self.state.inventory.append("flashlight")
        self.flashlight.toggle(self.state)

        apply_lighting(surface, "klatka", player, 0, self.flashlight, self.state, CorridorFlicker())

        ambient = surface.get_at((20, 20)).r
        center = surface.get_at((220, 178)).r
        side = surface.get_at((245, 224)).r
        outside_cone = surface.get_at((245, 120)).r
        fade_start = surface.get_at((255, 178)).r
        fade_middle = surface.get_at((280, 178)).r
        fade_end = surface.get_at((305, 178)).r
        tip = surface.get_at((319, 178)).r
        self.assertGreater(center, 240)
        self.assertGreater(side, ambient)
        self.assertLess(side, center)
        self.assertEqual(outside_cone, ambient)
        self.assertLess(fade_start, center)
        self.assertGreater(fade_start, fade_middle)
        self.assertGreater(fade_middle, fade_end)
        self.assertGreater(fade_end, tip)
        self.assertGreater(tip, ambient)
        self.assertLessEqual(tip - ambient, 6)

    def test_play_scene_binds_f_and_renders_with_lighting(self):
        app = App()
        app.state.inventory.append("flashlight")
        scene = app.scene = PlayScene(app)
        scene.room = scene.rooms["klatka"]
        app.state.room = "klatka"
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f))
        pygame.event.post(pygame.event.Event(pygame.QUIT))

        app.tick(0.1)

        self.assertTrue(scene.flashlight.on)
        self.assertLess(app.state.battery, 100)

    def test_wardrobe_gives_flashlight_and_batteries_recharge_it(self):
        content = load_content()
        rooms = load_rooms(content)
        state = GameState(battery=20)
        closet = next(obj for obj in rooms["mieszkanie"].objects if obj.id == "szafa_mieszkanie")
        laundry_battery = next(obj for obj in rooms["pralnia"].objects if obj.item == "battery")

        interact(closet, state, EventBus(), content)
        self.assertIn("flashlight", state.inventory)
        self.assertEqual(state.battery, 70)

        state.battery = 20
        interact(laundry_battery, state, EventBus(), content)
        self.assertGreater(state.battery, 20)


if __name__ == "__main__":
    unittest.main()