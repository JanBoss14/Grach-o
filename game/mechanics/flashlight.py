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
FLASHLIGHT_ORIGIN_X = 0.42
FLASHLIGHT_ORIGIN_Y = 0.43
LOW_BATTERY_RANGE_REDUCTION = 0.25
LOW_BATTERY_FLICKER_PERIOD = 0.62
LOW_BATTERY_FLICKER_ON_TIME = 0.44

AMBIENT_LIGHT = {  # 0 = czarno, 255 = pełna jasność
    "mieszkanie": 130,
    "klatka": 80,
    "sasiadka": 85,
    "lazienka": 70,
    "pralnia": 65,
    "piwnica": 45,
    "pokoj7": 30,
}
CORRIDOR_BULB_LIGHT = 175
CORRIDOR_FLICKER_MIN_WAIT = 5.0
CORRIDOR_FLICKER_MAX_WAIT = 10.0
CORRIDOR_FLICKER_PULSE_COUNT = 4
CORRIDOR_FLICKER_PULSE_ON_TIME = 0.075
CORRIDOR_FLICKER_PULSE_OFF_TIME = 0.105

APARTMENT_WINDOW_X = 183
APARTMENT_WINDOW_WIDTH = 111
APARTMENT_WINDOW_LIGHT = 112
APARTMENT_WINDOW_LIGHT_STEPS = 32
APARTMENT_BULB_POSITION = (394, 48)
APARTMENT_BULB_GLOW_SIZE = (205, 145)
APARTMENT_BULB_LIGHT = 36
APARTMENT_BULB_LIGHT_STEPS = 24
APARTMENT_BULB_FLICKER_MIN_WAIT = 2.0
APARTMENT_BULB_FLICKER_MAX_WAIT = 5.5
APARTMENT_BULB_PULSE_MIN_DURATION = 0.045
APARTMENT_BULB_PULSE_MAX_DURATION = 0.15
APARTMENT_BULB_MIN_PULSES = 3
APARTMENT_BULB_MAX_PULSES = 6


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


class ApartmentBulbFlicker:
    def __init__(self):
        self.brightness = 1.0
        self.wait = random.uniform(APARTMENT_BULB_FLICKER_MIN_WAIT, APARTMENT_BULB_FLICKER_MAX_WAIT)
        self.steps: list[tuple[float, float]] = []
        self.step_index = 0
        self.step_remaining = 0.0

    def _start_burst(self) -> None:
        pulse_levels = (0.0, 0.18, 0.55, 1.0)
        pulse_count = random.randint(APARTMENT_BULB_MIN_PULSES, APARTMENT_BULB_MAX_PULSES)
        self.steps = [
            (random.uniform(APARTMENT_BULB_PULSE_MIN_DURATION, APARTMENT_BULB_PULSE_MAX_DURATION),
             random.choice(pulse_levels))
            for _ in range(pulse_count)
        ]
        self.step_index = 0
        self.step_remaining = self.steps[0][0]
        self.brightness = self.steps[0][1]

    def update(self, dt: float) -> None:
        remaining = dt
        while True:
            if self.steps:
                elapsed = min(remaining, self.step_remaining)
                self.step_remaining -= elapsed
                remaining -= elapsed
                if self.step_remaining > 0 or remaining <= 0:
                    return
                self.step_index += 1
                if self.step_index == len(self.steps):
                    self.steps = []
                    self.brightness = 1.0
                    self.wait = random.uniform(APARTMENT_BULB_FLICKER_MIN_WAIT, APARTMENT_BULB_FLICKER_MAX_WAIT)
                    continue
                self.step_remaining = self.steps[self.step_index][0]
                self.brightness = self.steps[self.step_index][1]
                continue

            self.wait -= remaining
            if self.wait > 0:
                return
            remaining = -self.wait
            self._start_burst()
            if remaining <= 0:
                return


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
    origin = (
        player.centerx + facing * round(player.width * FLASHLIGHT_ORIGIN_X) - cam_x,
        player.top + round(player.height * FLASHLIGHT_ORIGIN_Y),
    )
    direction = 0 if facing >= 0 else math.pi
    half_angle = math.radians(cone_angle / 2)
    steps = 18
    points = [origin]
    for step in range(steps + 1):
        angle = direction - half_angle + 2 * half_angle * step / steps
        points.append((round(origin[0] + math.cos(angle) * reach), round(origin[1] + math.sin(angle) * reach)))
    return points


def _draw_apartment_window_light(light: pygame.Surface, cam_x: int) -> None:
    left = APARTMENT_WINDOW_X - cam_x
    right = left + APARTMENT_WINDOW_WIDTH
    outer = ((left, 105), (right, 105), (right + 156, 239), (left - 173, 239))
    inner = ((left + 18, 119), (right - 18, 119), (right + 55, 222), (left - 55, 222))
    for step in range(APARTMENT_WINDOW_LIGHT_STEPS + 1):
        progress = step / APARTMENT_WINDOW_LIGHT_STEPS
        points = [
            (
                round(outer_x + (inner_x - outer_x) * progress),
                round(outer_y + (inner_y - outer_y) * progress),
            )
            for (outer_x, outer_y), (inner_x, inner_y) in zip(outer, inner)
        ]
        alpha = round(APARTMENT_WINDOW_LIGHT * progress)
        pygame.draw.polygon(light, (0, 0, 0, alpha), points)


def _draw_apartment_bulb_light(light: pygame.Surface, cam_x: int, brightness: float) -> None:
    center_x = APARTMENT_BULB_POSITION[0] - cam_x
    center_y = APARTMENT_BULB_POSITION[1]
    width, height = APARTMENT_BULB_GLOW_SIZE
    for step in range(APARTMENT_BULB_LIGHT_STEPS + 1):
        progress = step / APARTMENT_BULB_LIGHT_STEPS
        scale = 1 - 0.88 * progress
        rect = pygame.Rect(0, 0, round(width * scale), round(height * scale))
        rect.center = (center_x, center_y)
        alpha = round(APARTMENT_BULB_LIGHT * brightness * progress)
        pygame.draw.ellipse(light, (0, 0, 0, alpha), rect)


def _apply_light(overlay: pygame.Surface, light: pygame.Surface) -> None:
    overlay.blit(light, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    light.fill((0, 0, 0, 0))


def apply_lighting(
    surface: pygame.Surface,
    room_id: str,
    player: pygame.Rect,
    cam_x: int,
    flashlight: Flashlight,
    state,
    corridor_flicker: CorridorFlicker,
    facing: int = 1,
    bulb_flicker: ApartmentBulbFlicker | None = None,
) -> None:
    ambient = AMBIENT_LIGHT.get(room_id, 90)
    if room_id == "klatka" and corridor_flicker.is_lit:
        ambient = CORRIDOR_BULB_LIGHT

    darkness = 255 - ambient
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, darkness))
    light = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    if room_id == "mieszkanie":
        bulb_brightness = bulb_flicker.brightness if bulb_flicker else 1.0
        _draw_apartment_bulb_light(light, cam_x, bulb_brightness)
        _apply_light(overlay, light)
        _draw_apartment_window_light(light, cam_x)
        _apply_light(overlay, light)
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
            alpha = round(darkness * progress)
            pygame.draw.polygon(light, (0, 0, 0, alpha), points)
        _apply_light(overlay, light)
    surface.blit(overlay, (0, 0))