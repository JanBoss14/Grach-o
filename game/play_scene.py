"""Główna scena rozgrywki. Plik współdzielony A i B: zmiany w nim zgłaszajcie na czacie, żeby uniknąć konfliktów."""
import random

import pygame

from .engine.config import HEIGHT, START_ROOM, START_SPAWN, WIDTH
from .engine.scene import Scene
from .mechanics.ghost import GHOST_START_GRACE, Ghost, Jumpscare, draw_danger_vignette
from .mechanics.flashlight import ApartmentBulbFlicker, CorridorFlicker, Flashlight, apply_lighting
from .mechanics.player import Player
from .mechanics.puzzles import create_puzzle
from .mechanics.spider import SpiderJumpscare
from .ui.dialogue_box import DialogueBox
from .ui.hud import draw_hud, draw_target_prompt, get_control_hints
from .ui.inventory import InventoryPanel
from .ui.notebook import Notebook
from .ui.task_popup import TaskPopup
from .world.interactions import has_item, interact
from .world.loader import load_content, load_rooms
from .world.room import DOOR_FRAMES

FADE_TIME = 0.25
REACH = 12  # o ile pikseli poza obiekt można stać, żeby go użyć
HIDE_DOOR_TIME = 0.6  # s, tyle szafa stoi otwarta przy wejściu/wyjściu gracza
CONTAINER_OPEN_TIME = 2.5  # s, tyle otwarta stoi szafa, zanim sama się zamknie
DOOR_FPS = 14  # klatek animacji drzwi na sekundę
DOOR_FADE_AT = 5.0  # od której klatki drzwi zaczyna się zaciemnienie
DOOR_HIDE_AT = 3.0  # od której klatki gracz "wchodzi" w drzwi i znika
BATHTUB_BARRIER_X = 160  # prawa krawędź wanny w łazience


class PlayScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.content = load_content()
        self.rooms = load_rooms(self.content)
        self.room = self.rooms[START_ROOM]
        self.app.state.room = self.room.id
        self.player = Player(self.room.spawns[START_SPAWN])
        self.dialogue = DialogueBox()
        note_sprites = {
            obj.note: obj.sprite
            for room in self.rooms.values()
            for obj in room.objects
            if obj.type == "note" and obj.note and obj.sprite
        }
        self.notebook = Notebook(self.content, note_sprites)
        self.inventory_panel = InventoryPanel(self.content)
        self.task_popup = TaskPopup(self.content.texts["cellar_task"])
        self.task_popup.show()
        self._room7_task_shown = False
        self.flashlight = Flashlight()
        self.ghost = Ghost()
        self.ghost.reset(cooldown=GHOST_START_GRACE)  # chwila spokoju na starcie gry
        self.jumpscare = None  # aktywny jumpscare po złapaniu przez zjawę
        self.final_jumpscare = False
        self.spider_scare = None
        self.time = 0.0
        self.corridor_flicker = CorridorFlicker()
        self.apartment_bulb_flicker = ApartmentBulbFlicker()
        self.puzzle = None
        self.hiding_in = None  # id kryjówki, w której siedzi gracz
        self.cam_x = 0
        self.fade = 0.0
        self.transition = None  # {"phase": "open"|"out"|"in", "door": Door}
        self.door_pos: dict[str, float] = {}  # klatka animacji drzwi wg klucza "pokój>cel"
        self.door_dir: dict[str, int] = {}  # +1 otwierają się, -1 zamykają się
        self.obj_timer: dict[str, float] = {}  # szafy-kontenery: ile sekund jeszcze stoją otwarte
        self.obj_pos: dict[str, float] = {}  # klatka animacji obiektów wieloklatkowych (szafy) wg id
        self._update_camera()
        audio = getattr(self.app, "audio", None)
        if audio:
            audio.set_ambience(self.room.id)

    # --- pomocnicze -------------------------------------------------------------------------

    def _update_camera(self) -> None:
        self.cam_x = int(max(0, min(self.room.width - WIDTH, self.player.x - WIDTH / 2)))

    def _in_reach(self, rect: pygame.Rect) -> bool:
        p = self.player.rect
        return p.left - REACH < rect.right and p.right + REACH > rect.left

    def _target(self):
        """Najbliższy obiekt lub drzwi w zasięgu: ("object"|"door", rzecz) albo None."""
        flags = self.app.state.flags
        if self.hiding_in:
            obj = next(o for o in self.room.objects if o.id == self.hiding_in)
            return ("object", obj)
        candidates = [("object", o) for o in self.room.objects if o.visible(flags) and self._in_reach(o.rect)]
        candidates += [("door", d) for d in self.room.doors if self._in_reach(d.rect)]
        if not candidates:
            return None
        return min(candidates, key=lambda c: abs(c[1].rect.centerx - self.player.x))

    def _prompt(self, target) -> str:
        kind, thing = target
        verbs = self.content.texts["verbs"]
        if kind == "door":
            return f"[E] {verbs['door']}: {thing.label}"
        if thing.can_hide:
            verb = verbs["hide_out"] if self.hiding_in else verbs["hide_in"]
            if thing.type != "hide":  # szafa: E otwiera / zabiera, H chowa
                if self.hiding_in:
                    return f"[H] {verb}"
                return f"{self._container_action(thing)}   [H] {verb}"
            return f"[E] {verb}: {thing.label}" if not self.hiding_in else f"[E] {verb}"
        return self._container_action(thing)

    def _container_action(self, thing) -> str:
        verbs = self.content.texts["verbs"]
        if thing.shows_items and f"opened:{thing.id}" in self.app.state.flags:
            remaining = thing.remaining_items(self.app.state.flags)
            if remaining:
                return f"[E] {verbs['pickup']}: {self.content.items[remaining[0]]['name']}"
        return f"[E] {verbs[thing.type]}: {thing.label}"

    def _key(self, door, room=None) -> str:
        return f"{(room or self.room).id}>{door.to}"

    def _update_doors(self, dt: float) -> None:
        for key, direction in list(self.door_dir.items()):
            pos = self.door_pos.get(key, 0.0) + direction * DOOR_FPS * dt
            pos = max(0.0, min(DOOR_FRAMES - 1.0, pos))
            self.door_pos[key] = pos
            if pos in (0.0, DOOR_FRAMES - 1.0):
                del self.door_dir[key]

    def _update_objects(self, dt: float) -> None:
        flags = self.app.state.flags
        for obj in self.room.objects:
            if obj.frames <= 2:
                continue
            last = obj.frames - 1.0
            if obj.type == "container":  # po otwarciu zamyka się sama
                self.obj_timer[obj.id] = max(0.0, self.obj_timer.get(obj.id, 0.0) - dt)
                has_loot = obj.shows_items and f"opened:{obj.id}" in flags and obj.remaining_items(flags)
                target = last if (self.obj_timer[obj.id] > 0 or has_loot) else 0.0
            else:
                target = last * obj.frame(flags, self.hiding_in)
            pos = self.obj_pos.get(obj.id, 0.0 if obj.type == "container" else target)
            step = DOOR_FPS * dt
            self.obj_pos[obj.id] = min(target, pos + step) if pos < target else max(target, pos - step)

    def _update_ghost(self, dt: float) -> None:
        state = self.app.state
        was_active = self.ghost.active
        result = self.ghost.update(
            dt,
            self.player.x,
            self.player.hidden,
            self.room.width,
            self.flashlight.beam_active(state),
            True,  # zjawa poluje także wtedy, gdy gracz nie wziął latarki (wtedy zawsze jest ciemno)
        )
        if self.ghost.active and not was_active:
            self.app.bus.emit("ghost_spawned", room=self.room.id)
        if result == "caught":
            self.jumpscare = Jumpscare()
            state.counters["ghost_caught"] = state.counters.get("ghost_caught", 0) + 1
            self.app.bus.emit("ghost_caught", room=self.room.id)

    def _after_jumpscare(self) -> None:
        """Po jumpscare przejdź do ekranu końca gry."""
        self.jumpscare = None
        if self.final_jumpscare:
            self.final_jumpscare = False
            from .ending_video_scene import EndingVideoScene

            self.app.scene = EndingVideoScene(self.app)
            return
        from .game_over_scene import GameOverScene

        self.app.scene = GameOverScene(self.app)

    def _enter(self, door) -> None:
        old = self.room
        for registry in (self.door_pos, self.door_dir):  # drzwi, przez które wyszliśmy, wracają do stanu zamkniętego
            registry.pop(self._key(door, old), None)
        self.room = self.rooms[door.to]
        self.app.state.room = self.room.id
        self.player.x = self.room.spawns[door.spawn]
        self._update_camera()
        if self.room.id == "piwnica" and not self._room7_task_shown:
            self.task_popup.show(self.content.texts["room7_task"])
            self._room7_task_shown = True
        back = next((d for d in self.room.doors if d.to == old.id), None)
        if back:  # drzwi za plecami są otwarte i zamykają się
            key = self._key(back)
            self.door_pos[key] = DOOR_FRAMES - 1.0
            self.door_dir[key] = -1
        self.ghost.reset(cooldown=3.0)  # zjawa zostaje w poprzednim pokoju
        self.app.bus.emit("room_entered", room=self.room.id)

    def _use_door(self, door) -> None:
        state, texts = self.app.state, self.content.texts
        unlocked = f"unlocked:{self.room.id}:{door.to}"
        if door.requires and unlocked not in state.flags and not has_item(state, door.requires):
            self.dialogue.show([door.locked_text or texts["door_locked"]])
            self.app.bus.emit("door_locked", id=door.to)
            return

        power_gate = next(
            (
                puzzle
                for puzzle in self.content.puzzles.values()
                if puzzle.get("unlocks_room") == door.to
                and puzzle.get("completion_flag") not in state.flags
            ),
            None,
        )
        if power_gate:
            self.dialogue.show([power_gate["door_locked"]])
            self.app.bus.emit("door_locked", id=door.to)
            return

        if door.requires and unlocked not in state.flags:
            state.flags.add(unlocked)
            name = self.content.items[door.requires]["name"]
            self.dialogue.show([texts["door_unlocked"].format(name=name)])
            self.app.bus.emit("door_unlocked", id=door.to)
            return
        self.transition = {"phase": "open", "door": door}
        self.door_dir[self._key(door)] = 1
        self.app.bus.emit("door_opening", id=door.to)

    def _use_object(self, obj) -> None:
        if obj.id in self.content.puzzles and f"solved:{obj.id}" not in self.app.state.flags:
            self.puzzle = create_puzzle(obj.id, self.content.puzzles[obj.id], self.app.state)
            return
        first_spider_open = (
            self.room.id == "sasiadka"
            and obj.id == "szafa_sasiadka"
            and f"opened:{obj.id}" not in self.app.state.flags
        )
        outcome = interact(obj, self.app.state, self.app.bus, self.content)
        if first_spider_open:
            self.dialogue.close()
            self.spider_scare = SpiderJumpscare()
        if obj.type == "container" and obj.frames > 2:
            self.obj_timer[obj.id] = CONTAINER_OPEN_TIME
        if outcome.toggle_hide:
            self._toggle_hide(obj)
        if outcome.messages and not first_spider_open:
            self.dialogue.show(outcome.messages)
        if outcome.read_note:
            self.notebook.show(self.app.state, outcome.read_note)

    def _toggle_hide(self, obj) -> None:
        if obj.type == "container":
            self.obj_timer[obj.id] = HIDE_DOOR_TIME  # drzwi szafy otwierają się i zamykają za graczem
        if self.hiding_in:
            self.hiding_in = None
            self.player.hidden = False
            self.app.bus.emit("hide_ended", id=obj.id)
        else:
            self.hiding_in = obj.id
            self.player.hidden = True
            self.player.x = obj.rect.centerx
            self.app.bus.emit("hide_started", id=obj.id)

    # --- pętla ------------------------------------------------------------------------------

    def on_escape(self) -> bool:
        if self.puzzle:
            self.puzzle = None
            return False
        if self.inventory_panel.open:
            self.inventory_panel.close()
            return False
        if self.notebook.open:
            self.notebook.close()
            return False
        if self.dialogue.active:
            self.dialogue.close()
            return False
        return True

    def update(self, dt: float) -> None:
        inp = self.app.input
        inventory_open = self.inventory_panel.open

        self.task_popup.update(dt)
        self.time += dt
        self.player.floor_y = self.room.floor_y
        self.player.height = self.room.player_height
        if self.jumpscare:
            self.jumpscare.update(dt)
            if self.jumpscare.finished:
                self._after_jumpscare()
            return
        if self.spider_scare:
            self.spider_scare.update(dt)
            if self.spider_scare.finished:
                self.spider_scare = None
                self.dialogue.show([self.content.texts["spider_reaction"]])
            return
        self._update_doors(dt)
        self._update_objects(dt)
        if inp.pressed("flashlight"):
            was_on = self.flashlight.on
            self.flashlight.toggle(self.app.state)
            if self.flashlight.on != was_on:
                self.app.bus.emit("flashlight_toggled", on=self.flashlight.on)
        flashlight_was_on = self.flashlight.on
        self.flashlight.update(dt, self.app.state)
        if flashlight_was_on and not self.flashlight.on and self.app.state.battery <= 0:
            self.app.bus.emit("flashlight_died")
        self.corridor_flicker.update(dt)
        self.apartment_bulb_flicker.update(dt)
        if inventory_open:
            if inp.pressed("inventory"):
                self.inventory_panel.close()
                self.app.bus.emit("ui_tick")
            self._update_ghost(dt)
            return

        if self.puzzle:
            puzzle = self.puzzle
            old_entered = getattr(puzzle, "entered", None)
            old_progress = getattr(puzzle, "progress", None)
            old_feedback = puzzle.feedback
            was_solved = puzzle.solved
            puzzle.update(inp, self.app.state)
            if old_entered is not None and puzzle.entered != old_entered:
                self.app.bus.emit("code_digit", id=puzzle.id)
            if old_entered is not None and (inp.pressed("puzzle_confirm") or inp.pressed("interact")):
                self.app.bus.emit("code_confirmed", id=puzzle.id)
            if old_progress is not None and puzzle.progress > old_progress:
                self.app.bus.emit("fuse_installed", id=puzzle.id)
            if puzzle.feedback != old_feedback and not puzzle.solved:
                if puzzle.feedback == puzzle.failure:
                    self.app.bus.emit("puzzle_failed", id=puzzle.id)
                elif old_entered is not None:
                    self.app.bus.emit("puzzle_incomplete", id=puzzle.id)
            if puzzle.solved:
                if not was_solved:
                    self.app.bus.emit("puzzle_solved", id=puzzle.id)
                self.app.state.flags.add(f"solved:{puzzle.id}")
                completion_flag = getattr(puzzle, "completion_flag", None)
                if completion_flag:
                    self.app.state.flags.add(completion_flag)
                self.puzzle = None
                messages = [puzzle.success]
                if getattr(puzzle, "interact_on_solved", True):
                    obj = next(o for o in self.room.objects if o.id == puzzle.id)
                    outcome = interact(obj, self.app.state, self.app.bus, self.content)
                    messages.extend(outcome.messages)
                self.dialogue.show(messages)
            self._update_ghost(dt)
            return
        if self.transition:
            if self.transition["phase"] == "open":
                door = self.transition["door"]
                door_pos = self.door_pos.get(self._key(door), 0.0)
                if door.to == "pokoj7":
                    if door_pos >= DOOR_FRAMES - 1:
                        self.transition = None
                        self.jumpscare = Jumpscare()
                        self.final_jumpscare = True
                        self.app.bus.emit("door7_opened", room=self.room.id)
                elif door_pos >= DOOR_FADE_AT:
                    self.transition["phase"] = "out"
            elif self.transition["phase"] == "out":
                self.fade = min(1.0, self.fade + dt / FADE_TIME)
                if self.fade >= 1.0:
                    self._enter(self.transition["door"])
                    self.transition["phase"] = "in"
            else:
                self.fade = max(0.0, self.fade - dt / FADE_TIME)
                if self.fade <= 0.0:
                    self.transition = None
            return

        if self.notebook.open:
            if inp.pressed("notebook") or inp.pressed("interact"):
                self.notebook.close()
                self.app.bus.emit("ui_tick")
            else:
                old_index = self.notebook.index
                self.notebook.handle(inp, self.app.state)
                if self.notebook.index != old_index:
                    self.app.bus.emit("ui_move")
            return
        if self.dialogue.active:
            if inp.pressed("interact"):
                self.dialogue.advance()
                self.app.bus.emit("ui_tick")
            return
        if inp.pressed("inventory"):
            self.inventory_panel.open = True
            self.app.bus.emit("ui_tick")
            return
        if inp.pressed("notebook"):
            self.notebook.show(self.app.state)
            self.app.bus.emit("ui_tick")
            return

        left_boundary = BATHTUB_BARRIER_X if self.room.id == "lazienka" else None
        self.player.update(dt, inp.axis(), self.room.width, left_boundary)
        self._update_camera()
        self._update_ghost(dt)
        if self.jumpscare:
            return
        target = self._target()
        if not target:
            return
        kind, thing = target
        if kind == "object" and thing.can_hide and thing.type != "hide":  # szafa-kryjówka
            if inp.pressed("hide") or (self.hiding_in and inp.pressed("interact")):
                self._toggle_hide(thing)
                return
        wants_hide = inp.pressed("hide") and kind == "object" and thing.type == "hide"
        if inp.pressed("interact") or wants_hide:
            self._use_door(thing) if kind == "door" else self._use_object(thing)

    def draw(self, surface: pygame.Surface) -> None:
        state = self.app.state
        self.player.floor_y = self.room.floor_y
        self.player.height = self.room.player_height
        self.room.draw_background(surface, self.cam_x)
        self.room.draw_doors(surface, self.cam_x, self.door_pos)
        self.room.draw_objects(surface, self.cam_x, state.flags, self.hiding_in, self.obj_pos)
        walking_in = (
            self.transition
            and self.transition["phase"] in ("open", "out")
            and self.door_pos.get(self._key(self.transition["door"]), 0.0) >= DOOR_HIDE_AT
        )
        if not walking_in:
            self.player.draw(surface, self.cam_x, self.flashlight.on)
        self.room.draw_foreground(surface, self.cam_x)
        self.ghost.draw(surface, self.cam_x, self.room.floor_y, self.room.player_height)

        apply_lighting(
            surface,
            self.room.id,
            self.player.rect,
            self.cam_x,
            self.flashlight,
            state,
            self.corridor_flicker,
            self.player.facing,
            self.apartment_bulb_flicker,
        )

        self.ghost.draw_eyes(surface, self.cam_x, self.room.floor_y, self.room.player_height)
        danger = self.ghost.danger(self.player.x)
        draw_danger_vignette(surface, danger, self.time)

        busy = self.transition or self.dialogue.active or self.notebook.open or self.puzzle
        target = None if busy else self._target()
        if target:
            draw_target_prompt(surface, self._prompt(target), target[1].rect, self.cam_x)

        draw_hud(
            surface,
            state,
            self.content,
            self.room.name,
            get_control_hints(self.content.texts, state, target, bool(self.hiding_in)),
        )
        self.inventory_panel.draw(surface, state)
        self.dialogue.draw(surface)
        self.notebook.draw(surface, state)
        if self.puzzle:
            self.puzzle.draw(surface)

        if self.fade > 0:
            veil = pygame.Surface((WIDTH, HEIGHT))
            veil.set_alpha(int(255 * self.fade))
            surface.blit(veil, (0, 0))

        if self.jumpscare:
            self.jumpscare.draw(surface)
            return
        if self.spider_scare:
            self.spider_scare.draw(surface)
            return
        if danger > 0.05:  # im bliżej zjawa, tym mocniej drży obraz
            amp = 2.4 * danger * danger
            dx, dy = round(random.uniform(-amp, amp)), round(random.uniform(-amp, amp))
            if dx or dy:
                frame = surface.copy()
                surface.fill((0, 0, 0))
                surface.blit(frame, (dx, dy))

        self.task_popup.draw(surface)
