"""Dźwięk gry: mapowanie zdarzeń i lokacji jest konfigurowane w data/audio.json."""
import json
import random

import pygame

from . import assets
from .config import DATA_DIR


class AudioManager:
    def __init__(self, bus):
        try:
            data = json.loads((DATA_DIR / "audio.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        self.cues = data.get("cues", {})
        self.events = data.get("events", {})
        self.ambience = data.get("ambience", {})
        self.music = data.get("music", {})
        self.room_events = data.get("room_events", {})
        self.settings = data.get("settings", {})
        self.current_ambience = None
        self._ambient_channels = []
        self._music_active = False
        self._heartbeat_channel = None
        self._heartbeat_active = False
        self._room_events_played: set[str] = set()
        self._step_timer = 0.0
        self._steps_behind_timer = 0.0
        self._gameplay_active = False

        for event_name in self.events:
            bus.on(event_name, self._event_handler(event_name))
        bus.on("room_entered", self._on_room_entered)

    def _event_handler(self, event_name):
        def handle(**data):
            self._on_event(event_name, data)

        return handle

    def _cues_for_event(self, rule, data: dict) -> list[str]:
        if isinstance(rule, str):
            return [rule]
        if isinstance(rule, list):
            return rule
        if isinstance(rule, dict):
            cue = rule.get("by_id", {}).get(data.get("id"), rule.get("default"))
            if isinstance(cue, str):
                return [cue]
            if isinstance(cue, list):
                return cue
        return []

    def _on_event(self, event_name: str, data: dict) -> None:
        for cue in self._cues_for_event(self.events.get(event_name), data):
            self.play(cue)

    def _on_room_entered(self, room: str, **_data) -> None:
        self.set_ambience(room)
        event = self.room_events.get(room, {})
        if event.get("once") and room in self._room_events_played:
            return
        for cue in event.get("cues", []):
            self.play(cue)
        if event.get("once"):
            self._room_events_played.add(room)

    def play(self, cue_id: str):
        cue = self.cues.get(cue_id)
        if not cue:
            return None
        sound = assets.sound(cue.get("file", ""))
        if sound is None:
            return None
        try:
            sound.set_volume(cue.get("volume", 0.5))
            if cue.get("loop"):
                return sound.play(-1)
            return sound.play()
        except pygame.error:
            return None

    def set_ambience(self, location: str | None) -> None:
        if location == self.current_ambience:
            return
        self.current_ambience = location
        for channel in self._ambient_channels:
            self._stop_channel(channel)
        self._ambient_channels = []

        for index, cue_id in enumerate(self.ambience.get(location, [])[:2]):
            cue = self.cues.get(cue_id, {})
            sound = assets.sound(cue.get("file", ""))
            if sound is None:
                continue
            try:
                channel = pygame.mixer.Channel(index)
                channel.set_volume(cue.get("volume", 0.3))
                channel.play(sound, loops=-1, fade_ms=500)
                self._ambient_channels.append(channel)
            except pygame.error:
                continue

    @staticmethod
    def _stop_channel(channel) -> None:
        if channel is None:
            return
        try:
            channel.fadeout(350)
        except pygame.error:
            pass

    def _update_footsteps(self, dt: float, scene) -> None:
        player = getattr(scene, "player", None)
        room = getattr(scene, "room", None)
        if player is None or room is None:
            self._step_timer = 0.0
            return

        busy = any(
            getattr(getattr(scene, panel, None), "open", False)
            for panel in ("inventory_panel", "notebook")
        )
        moving = (
            player.moving
            and not player.hidden
            and not busy
            and not getattr(scene, "transition", None)
            and not getattr(scene, "puzzle", None)
            and not getattr(getattr(scene, "dialogue", None), "active", False)
            and not getattr(scene, "jumpscare", None)
            and not getattr(scene, "spider_scare", None)
        )
        if not moving:
            self._step_timer = 0.0
            return

        self._step_timer -= dt
        if self._step_timer <= 0:
            self.play("stairs" if room.id == "klatka" else "step")
            self._step_timer = self.settings.get("step_interval", 0.38)

    def _steps_behind_delay(self) -> float:
        return random.uniform(
            self.settings.get("steps_behind_interval_min", 12.0),
            self.settings.get("steps_behind_interval_max", 20.0),
        )

    def _update_heartbeat(self, scene) -> None:
        player = getattr(scene, "player", None)
        room = getattr(scene, "room", None)
        state = getattr(getattr(scene, "app", None), "state", None)
        depleted = bool(
            player is not None
            and room is not None
            and state is not None
            and getattr(state, "battery", 100.0) <= 0
        )
        if depleted and not self._heartbeat_active:
            self._heartbeat_channel = self.play("heartbeat")
            self._heartbeat_active = True
        elif not depleted and self._heartbeat_active:
            self._stop_channel(self._heartbeat_channel)
            self._heartbeat_channel = None
            self._heartbeat_active = False

    def _start_music(self) -> None:
        if not self.music or not assets.load_music(self.music.get("file", "")):
            return
        try:
            pygame.mixer.music.set_volume(self.music.get("volume", 0.14))
            pygame.mixer.music.play(-1, fade_ms=1000)
            self._music_active = True
        except pygame.error:
            return

    def _stop_music(self) -> None:
        if not self._music_active:
            return
        try:
            pygame.mixer.music.fadeout(700)
        except pygame.error:
            pass
        self._music_active = False

    def update(self, dt: float, scene) -> None:
        player = getattr(scene, "player", None)
        room = getattr(scene, "room", None)
        if player is None or room is None:
            self._step_timer = 0.0
            self._steps_behind_timer = 0.0
            self._gameplay_active = False
            self._stop_music()
            self._update_heartbeat(scene)
            return

        if not self._gameplay_active:
            self._gameplay_active = True
            self._steps_behind_timer = self._steps_behind_delay()
            self._start_music()
        self._update_footsteps(dt, scene)
        if not getattr(scene, "jumpscare", None) and not getattr(scene, "spider_scare", None):
            self._steps_behind_timer -= dt
            if self._steps_behind_timer <= 0:
                self.play("steps_behind")
                self._steps_behind_timer = self._steps_behind_delay()
        self._update_heartbeat(scene)

    def close(self) -> None:
        self.set_ambience(None)
        self._stop_music()
        self._stop_channel(self._heartbeat_channel)
        self._heartbeat_channel = None
        self._heartbeat_active = False