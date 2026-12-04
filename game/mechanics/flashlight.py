import math
import random

import pygame

from ..engine.config import HEIGHT, WIDTH

LOW_BATTERY_THRESHOLD = 30.0
BATTERY_DRAIN_PER_SECOND = 1.5
BATTERY_RECHARGE_AMOUNT = 50.0
NORMAL_LIGHT_RANGE = 205
LIGHT_CONE_ANGLE = 44
LIGHT_EDGE_SOFTNESS = 0.52
LOW_BATTERY_RANGE_REDUCTION = 0.25
LOW_BATTERY_FLICKER_PERIOD = 0.62
LOW_BATTERY_FLICKER_ON_TIME = 0.44

AMBIENT_LIGHT = {
    "mieszkanie": 255,
    "klatka": 72,
    "sasiadka": 72,
    "lazienka": 52,
    "pralnia": 48,
    "piwnica": 34,
    "pokoj7": 30,
}
CORRIDOR_BULB_LIGHT = 150
CORRIDOR_FLICKER_MIN_WAIT = 5.0
CORRIDOR_FLICKER_MAX_WAIT = 10.0
CORRIDOR_FLICKER_PULSE_COUNT = 4
CORRIDOR_FLICKER_PULSE_ON_TIME = 0.075
CORRIDOR_FLICKER_PULSE_OFF_TIME = 0.105


class Flashlight:
    def __init__(self):
        self.on = False
        self.flicker_time = 0.0

    def toggle(self, state) -> bool:
        if "flashlight" not in state.inventory or state.battery <= 0:
            self.on = False
            return False
        self.on = not self.on
        return self.on

    def update(self, dt: float, state) -> None:
        state.battery = max(0.0, min(100.0, state.battery))
        if self.on:
            state.battery = max(0.0, state.battery - BATTERY_DRAIN_PER_SECOND * dt)
            if state.battery == 0:
                self.on = False
        self.flicker_time += dt

    def beam_active(self, state) -> bool:
        if not self.on or state.battery <= 0:
            return False
        if state.battery > LOW_BATTERY_THRESHOLD:
            return True
        return self.flicker_time % LOW_BATTERY_FLICKER_PERIOD < LOW_BATTERY_FLICKER_ON_TIME


class CorridorFlicker:
    def __init__(self):
        self.wait = random.uniform(CORRIDOR_FLICKER_MIN_WAIT, CORRIDOR_FLICKER_MAX_WAIT)
        self.burst_time = 0.0
        self.burst_active = False

    @property
    def is_lit(self) -> bool:
        if not self.burst_active:
            return False
        pulse_period = CORRIDOR_FLICKER_PULSE_ON_TIME + CORRIDOR_FLICKER_PULSE_OFF_TIME
        pulse = int(self.burst_time / pulse_period)
        return (
            pulse < CORRIDOR_FLICKER_PULSE_COUNT
            and self.burst_time % pulse_period < CORRIDOR_FLICKER_PULSE_ON_TIME
        )

    def update(self, dt: float) -> None:
        if not self.burst_active:
            self.wait -= dt
            if self.wait > 0:
                return
            dt = -self.wait
            self.burst_active = True
            self.burst_time = 0.0

        self.burst_time += dt
        pulse_period = CORRIDOR_FLICKER_PULSE_ON_TIME + CORRIDOR_FLICKER_PULSE_OFF_TIME
        burst_duration = pulse_period * CORRIDOR_FLICKER_PULSE_COUNT
        if self.burst_time >= burst_duration:
            self.burst_active = False
            self.burst_time = 0.0
            self.wait = random.uniform(CORRIDOR_FLICKER_MIN_WAIT, CORRIDOR_FLICKER_MAX_WAIT)


def flashlight_range(battery: float) -> float:
    if battery >= LOW_BATTERY_THRESHOLD:
        return NORMAL_LIGHT_RANGE
    remaining = max(0.0, battery) / LOW_BATTERY_THRESHOLD
    return NORMAL_LIGHT_RANGE * (1 - LOW_BATTERY_RANGE_REDUCTION * (1 - remaining))


def recharge_battery(state, amount: float = BATTERY_RECHARGE_AMOUNT) -> None:
    state.battery = min(100.0, state.battery + amount)


def _beam_points(
    player: pygame.Rect,
    cam_x: int,
    facing: int,
    reach: float,
    cone_angle: float = LIGHT_CONE_ANGLE,
) -> list[tuple[int, int]]:
    origin = (player.centerx - cam_x, player.top + player.height // 3)
    direction = 0 if facing >= 0 else math.pi
    half_angle = math.radians(cone_angle / 2)
    steps = 18
    points = [origin]
    for step in range(steps + 1):
        angle = direction - half_angle + 2 * half_angle * step / steps
        points.append((round(origin[0] + math.cos(angle) * reach), round(origin[1] + math.sin(angle) * reach)))
    return points


def apply_lighting(
    surface: pygame.Surface,
    room_id: str,
    player: pygame.Rect,
    cam_x: int,
    flashlight: Flashlight,
    state,
    corridor_flicker: CorridorFlicker,
    facing: int = 1,
) -> None:
    if room_id == "mieszkanie":
        return

    ambient = AMBIENT_LIGHT.get(room_id, 42)
    if room_id == "klatka" and corridor_flicker.is_lit:
        ambient = CORRIDOR_BULB_LIGHT

    darkness = 255 - ambient
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, darkness))
    if flashlight.beam_active(state):
        reach = flashlight_range(state.battery)
        inner_scale = 1 - LIGHT_EDGE_SOFTNESS
        outer_points = _beam_points(player, cam_x, facing, reach)
        inner_points = _beam_points(player, cam_x, facing, reach * inner_scale, LIGHT_CONE_ANGLE * inner_scale)
        for step in range(49):
            progress = step / 48
            points = [
                (
                    round(outer_x + (inner_x - outer_x) * progress),
                    round(outer_y + (inner_y - outer_y) * progress),
                )
                for (outer_x, outer_y), (inner_x, inner_y) in zip(outer_points, inner_points)
            ]
            alpha = round(darkness * (1 - progress))
            pygame.draw.polygon(overlay, (0, 0, 0, alpha), points)
    surface.blit(overlay, (0, 0))