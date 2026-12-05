import random
import unittest

import pygame

from game.mechanics.ghost import Ghost


class GhostTests(unittest.TestCase):
    def make(self):
        return Ghost(random.Random(1))

    def run_dark(self, ghost, seconds, player_x=300, hidden=False, beam=False, enabled=True, width=900, dt=0.1):
        result = None
        for _ in range(int(seconds / dt)):
            result = ghost.update(dt, player_x, hidden, width, beam, enabled) or result
        return result

    def test_no_ghost_without_flashlight(self):
        ghost = self.make()
        self.run_dark(ghost, 30, enabled=False)
        self.assertFalse(ghost.active)

    def test_appears_after_some_time_in_the_dark(self):
        ghost = self.make()
        self.run_dark(ghost, 2)
        self.assertFalse(ghost.active)
        self.run_dark(ghost, 10)
        self.assertTrue(ghost.active)

    def test_hunts_and_catches_standing_player(self):
        ghost = self.make()
        result = self.run_dark(ghost, 60)
        self.assertEqual(result, "caught")

    def test_flashlight_drives_ghost_away(self):
        ghost = self.make()
        self.run_dark(ghost, 12)
        self.assertTrue(ghost.active)
        result = self.run_dark(ghost, 3, beam=True)
        self.assertIsNone(result)
        self.assertFalse(ghost.active)
        self.assertGreater(ghost.cooldown, 0)

    def test_hidden_player_is_safe_and_ghost_leaves(self):
        ghost = self.make()
        result = self.run_dark(ghost, 60, hidden=True)
        self.assertIsNone(result)

    def test_leaving_hiding_spot_in_front_of_ghost_is_fatal(self):
        ghost = self.make()
        self.run_dark(ghost, 25, hidden=True, dt=0.1)
        while ghost.state != "searching":
            self.run_dark(ghost, 0.1, hidden=True)
        self.assertEqual(self.run_dark(ghost, 0.2, hidden=False), "caught")


if __name__ == "__main__":
    unittest.main()
