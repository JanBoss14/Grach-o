import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame

from game.engine import assets
from game.engine.config import HEIGHT, WIDTH
from game.engine.state import GameState
from game.ui.notebook import NOTE_PAPER_SIZE, Notebook
from game.world.loader import load_content, load_rooms


class RecordingSurface:
    def __init__(self):
        self.blits = []

    def blit(self, source, destination):
        self.blits.append(pygame.Rect(destination, source.get_size()))


def load_note_sprites():
    return {
        obj.note: obj.sprite
        for room in load_rooms().values()
        for obj in room.objects
        if obj.type == "note" and obj.note and obj.sprite
    }


class NotePresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_all_map_notes_use_their_assigned_sprites(self):
        expected_sprites = {
            "n01": "kartka 1",
            "n02": "kartka 2",
            "n03": "ogloszenie",
            "n04": "04_zapiski_sasiadki",
            "n05": "05_kartka_przy_telefonie",
            "n06": "06_kartka_na_lusterku",
            "n07": "07_kartka_w_pralni",
            "n08": "08_notatka_konserwatora",
            "n09": "09_naciecia_na_scianie",
            "n10": "10_kartka_z_pokoju_7",
        }
        notes = {
            obj.note: obj
            for room in load_rooms().values()
            for obj in room.objects
            if obj.type == "note"
        }

        self.assertEqual(set(notes), set(expected_sprites))
        for note_id, sprite in expected_sprites.items():
            with self.subTest(note_id=note_id):
                self.assertEqual(notes[note_id].sprite, sprite)
                self.assertTrue(assets.exists(sprite))

    def test_stairwell_announcement_uses_wall_art_until_pickup(self):
        room = load_rooms()["klatka"]
        note = next(obj for obj in room.objects if obj.id == "n03")

        self.assertEqual(note.sprite, "ogloszenie")
        self.assertEqual(note.size, (48, 30))
        self.assertTrue(assets.exists("03_ogloszenie_administracji"))
        with patch("game.world.room.assets.frames", wraps=assets.frames) as frames:
            room.draw_objects(RecordingSurface(), 0, set())
        self.assertIn("ogloszenie", [call.args[0] for call in frames.call_args_list])

    def test_notebook_shows_administration_announcement_paper(self):
        notebook = Notebook(load_content(), load_note_sprites())
        state = GameState()
        state.notes.add("n03")
        notebook.show(state, "n03")
        surface = pygame.Surface((WIDTH, HEIGHT))

        with patch("game.ui.notebook.assets.image", wraps=assets.image) as image:
            notebook.draw(surface, state)

        self.assertIn(
            ("03_ogloszenie_administracji", (186, 260)),
            [call.args[:2] for call in image.call_args_list],
        )
        self.assertNotIn("note_paper", [call.args[0] for call in image.call_args_list])

    def test_notebook_shows_each_provided_note_image_instead_of_its_text(self):
        content = load_content()
        note_sprites = {
            obj.note: obj.sprite
            for room in load_rooms().values()
            for obj in room.objects
            if obj.type == "note" and obj.note != "n03"
        }
        notebook = Notebook(content, note_sprites)
        surface = pygame.Surface((WIDTH, HEIGHT))

        self.assertEqual(set(note_sprites), {f"n{i:02}" for i in range(1, 11)} - {"n03"})
        for note_id, sprite in note_sprites.items():
            with self.subTest(note_id=note_id):
                state = GameState()
                state.notes.add(note_id)
                notebook.show(state, note_id)

                with patch("game.ui.notebook.assets.image", wraps=assets.image) as image, patch(
                    "game.ui.notebook.assets.text", wraps=assets.text
                ) as text:
                    notebook.draw(surface, state)

                self.assertIn(
                    (sprite, NOTE_PAPER_SIZE),
                    [call.args[:2] for call in image.call_args_list],
                )
                rendered_strings = [call.args[0] for call in text.call_args_list]
                self.assertNotIn(content.notes[note_id]["title"], rendered_strings)
                self.assertNotIn(content.notes[note_id]["text"], rendered_strings)

    def test_cabinet_note_uses_the_provided_paper_sprite(self):
        room = load_rooms()["mieszkanie"]
        note = next(obj for obj in room.objects if obj.id == "n01")

        self.assertEqual(note.sprite, "kartka 1")
        self.assertEqual(note.size, (16, 20))
        self.assertTrue(assets.exists(note.sprite))

    def test_cabinet_note_lies_on_the_nightstand_until_pickup(self):
        room = load_rooms()["mieszkanie"]
        surface = RecordingSurface()
        with patch("game.world.room.assets.frames", wraps=assets.frames) as frames:
            with patch(
                "game.world.room.pygame.transform.rotate", wraps=pygame.transform.rotate
            ) as rotate:
                room.draw_objects(surface, 0, set())

        drawn_sprites = [call.args[0] for call in frames.call_args_list]
        self.assertIn("kartka 1", drawn_sprites)
        rotate.assert_not_called()
        self.assertEqual(surface.blits[0], pygame.Rect(142, 166, 16, 20))

        taken_surface = RecordingSurface()
        room.draw_objects(taken_surface, 0, {"taken:n01"})
        self.assertFalse(any(rect == pygame.Rect(142, 166, 16, 20) for rect in taken_surface.blits))

    def test_notebook_uses_paper_image_when_inspecting_the_collected_note(self):
        content = load_content()
        notebook = Notebook(content, load_note_sprites())
        state = GameState()
        state.notes.add("n01")
        surface = pygame.Surface((WIDTH, HEIGHT))
        with patch("game.ui.notebook.assets.image", wraps=assets.image) as image:
            notebook.draw(surface, state)
            image.assert_not_called()

            notebook.show(state, "n01")
            notebook.draw(surface, state)

        self.assertEqual(image.call_args.args[0], "kartka 1")

    def test_notebook_contains_only_collected_notes_not_inventory_items(self):
        content = load_content()
        notebook = Notebook(content, load_note_sprites())
        state = GameState(inventory=["flashlight", "battery"], notes={"n01", "flashlight"})

        self.assertEqual(notebook._ids(state), ["n01"])

    def test_cabinet_note_image_is_centered_and_has_navigation(self):
        content = load_content()
        notebook = Notebook(content, load_note_sprites())
        state = GameState()
        state.notes.add("n01")
        notebook.open = True
        surface = RecordingSurface()
        with patch("game.ui.notebook.assets.image", wraps=assets.image) as image:
            notebook.draw(surface, state)

        self.assertEqual(image.call_args.args[:2], ("kartka 1", NOTE_PAPER_SIZE))
        self.assertEqual(
            surface.blits[0],
            pygame.Rect(
                (WIDTH - NOTE_PAPER_SIZE[0]) // 2,
                (HEIGHT - NOTE_PAPER_SIZE[1]) // 2,
                *NOTE_PAPER_SIZE,
            ),
        )
        self.assertEqual(len(surface.blits), 2)


if __name__ == "__main__":
    unittest.main()