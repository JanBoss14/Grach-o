"""Zjawa: gdy zgaśnie latarka, wychodzi z ciemności i skrada się do gracza. Złapanie = jumpscare.

Zasady (CLAUDE.md: postać jest widoczna i groźna tylko przy zgaszonej latarce):
- zjawa pojawia się po kilku sekundach w ciemności w danym pokoju (także gdy gracz nie wziął latarki),
- włączona latarka ją odpędza (znika i wraca dopiero po jakimś czasie),
- ukrycie w szafie ratuje: zjawa chwilę węszy przy kryjówce i odchodzi; wyjście przed nią kończy się złapaniem.
"""
import math
import random
import struct
from array import array

import pygame

from ..engine import assets
from ..engine.config import ASSETS_DIR, HEIGHT, WIDTH

GHOST_FRAMES = 10  # zjawa.png: 10 klatek w jednym wierszu
GHOST_ASPECT = 123 / 336  # szerokość / wysokość komórki
GHOST_HEIGHT_FACTOR = 1.12  # zjawa jest odrobinę wyższa od gracza
GHOST_FPS = 6
EYE_X = (0.54, 0.62)  # położenie oczu jako ułamek szerokości / wysokości komórki
EYE_Y = 0.113
HOVER = 5  # px nad podłogą (zjawa lewituje)

DARK_BEFORE_SPAWN = (5.0, 9.0)  # s w ciemności, zanim zjawa się pojawi
SPAWN_DISTANCE = (190, 300)  # px od gracza
SPEED = 46  # px/s (gracz 90)
CATCH_DISTANCE = 22
SEARCH_TIME = 3.5  # s węszenia przy szafie
FADE_IN = 1.6
FADE_OUT = 0.8
BEAM_CONFIRM = 0.2  # s ciągłego światła, zanim zjawa ucieknie (nie reaguje na mrugnięcie latarki)
COOLDOWN_AFTER_LIGHT = 10.0
COOLDOWN_AFTER_LEFT = 14.0
COOLDOWN_AFTER_CATCH = 25.0
GHOST_START_GRACE = 20.0  # s spokoju na początku gry, zanim zjawa zacznie polować
DANGER_RANGE = 200  # px, w jakiej odległości zaczynają się drgania i czerwone zabarwienie


class Ghost:
    def __init__(self, rng: random.Random | None = None):
        self.rng = rng or random.Random()
        self.state = "dormant"  # dormant | hunting | searching | fleeing
        self.x = 0.0
        self.facing = 1
        self.alpha = 0.0
        self.anim = 0.0
        self.dark_time = 0.0
        self.wait = self.rng.uniform(*DARK_BEFORE_SPAWN)
        self.cooldown = 0.0
        self.next_cooldown = COOLDOWN_AFTER_LIGHT
        self.search_t = 0.0
        self.beam_t = 0.0

    # --- sterowanie ---------------------------------------------------------------------------

    @property
    def active(self) -> bool:
        return self.state != "dormant"

    def reset(self, cooldown: float = 0.0) -> None:
        """Zjawa znika (np. po zmianie pokoju albo po złapaniu gracza)."""
        self.state = "dormant"
        self.alpha = 0.0
        self.dark_time = 0.0
        self.beam_t = 0.0
        self.cooldown = cooldown
        self.wait = self.rng.uniform(*DARK_BEFORE_SPAWN)

    def _spawn(self, player_x: float, room_width: int) -> None:
        distance = self.rng.uniform(*SPAWN_DISTANCE)
        sides = [s for s in (-1, 1) if 24 <= player_x + s * distance <= room_width - 24]
        side = self.rng.choice(sides) if sides else (1 if player_x < room_width / 2 else -1)
        self.x = max(24.0, min(room_width - 24.0, player_x + side * distance))
        self.facing = -side
        self.alpha = 0.0
        self.state = "hunting"

    def _flee(self, cooldown: float) -> None:
        self.state = "fleeing"
        self.next_cooldown = cooldown

    def update(
        self,
        dt: float,
        player_x: float,
        player_hidden: bool,
        room_width: int,
        beam_on: bool,
        enabled: bool,
    ) -> str | None:
        """Zwraca "caught", gdy zjawa złapała gracza."""
        self.anim += dt
        self.cooldown = max(0.0, self.cooldown - dt)
        self.beam_t = self.beam_t + dt if beam_on else 0.0
        dist = abs(self.x - player_x)

        if self.state == "dormant":
            if beam_on or not enabled or self.cooldown > 0:
                self.dark_time = 0.0
                return None
            self.dark_time += dt
            if self.dark_time >= self.wait:
                self._spawn(player_x, room_width)
            return None

        if not enabled or (beam_on and self.beam_t >= BEAM_CONFIRM):
            if self.state != "fleeing":
                self._flee(COOLDOWN_AFTER_LIGHT)

        if self.state == "fleeing":
            self.alpha = max(0.0, self.alpha - dt / FADE_OUT)
            away = 1 if self.x >= player_x else -1
            self.x = max(0.0, min(room_width, self.x + away * 110 * dt))
            self.facing = away
            if self.alpha <= 0:
                self.reset(self.next_cooldown)
            return None

        self.alpha = min(1.0, self.alpha + dt / FADE_IN)
        step = 1 if player_x >= self.x else -1

        if self.state == "hunting":
            self.facing = step
            creep = 0.35 + 0.65 * abs(math.sin(self.anim * 1.1))  # skrada się: przyspiesza i zwalnia
            self.x += step * SPEED * creep * dt
            dist = abs(self.x - player_x)
            if player_hidden:
                if dist < 30:
                    self.state, self.search_t = "searching", 0.0
            elif dist < CATCH_DISTANCE and self.alpha > 0.5:
                return "caught"
            return None

        # searching: stoi przy szafie i węszy
        self.search_t += dt
        self.x += math.sin(self.anim * 2.3) * 6 * dt
        if not player_hidden and dist < 70:
            return "caught"  # gracz wyszedł tuż przed zjawą
        if self.search_t >= SEARCH_TIME:
            self._flee(COOLDOWN_AFTER_LEFT)
        return None

    def danger(self, player_x: float) -> float:
        """0..1: jak groźnie blisko jest zjawa (steruje drganiem i czerwonym zabarwieniem)."""
        if self.state not in ("hunting", "searching"):
            return 0.0
        return max(0.0, min(1.0, 1 - abs(self.x - player_x) / DANGER_RANGE)) * self.alpha

    # --- rysowanie ----------------------------------------------------------------------------

    def _cell(self, player_height: int) -> tuple[int, int]:
        h = round(player_height * GHOST_HEIGHT_FACTOR)
        return round(h * GHOST_ASPECT), h

    def _frame(self, player_height: int):
        cell = self._cell(player_height)
        frames = assets.frames("zjawa", cell, GHOST_FRAMES, (60, 50, 60), "zjawa")
        return frames, int(self.anim * GHOST_FPS) % GHOST_FRAMES, cell

    def _pos(self, cam_x: int, floor_y: int, cell) -> tuple[int, int]:
        bob = round(2 * math.sin(self.anim * 2))
        return round(self.x - cell[0] / 2 - cam_x), floor_y - cell[1] - HOVER + bob

    def draw(self, surface: pygame.Surface, cam_x: int, floor_y: int, player_height: int) -> None:
        if not self.active or self.alpha <= 0:
            return
        frames, idx, cell = self._frame(player_height)
        sprite = frames[idx].copy()
        if self.facing < 0:
            sprite = pygame.transform.flip(sprite, True, False)
        sprite.set_alpha(int(255 * self.alpha))
        surface.blit(sprite, self._pos(cam_x, floor_y, cell))

    def _eyes(self, frames, idx: int, cell) -> list[tuple[int, int]]:
        # pozycja oczu w komórce (zmierzona na zjawa.png; w każdej klatce prawie ta sama)
        return [(round(cell[0] * fx), round(cell[1] * EYE_Y)) for fx in EYE_X]

    def draw_eyes(self, surface: pygame.Surface, cam_x: int, floor_y: int, player_height: int) -> None:
        """Oczy świecą ponad ciemnością (rysowane po nałożeniu oświetlenia)."""
        if not self.active or self.alpha <= 0:
            return
        frames, idx, cell = self._frame(player_height)
        ox, oy = self._pos(cam_x, floor_y, cell)
        flicker = 0.75 + 0.25 * math.sin(self.anim * 9)
        for ex, ey in self._eyes(frames, idx, cell):
            if self.facing < 0:
                ex = cell[0] - ex
            cx, cy = ox + ex, oy + ey
            halo = pygame.Surface((13, 9), pygame.SRCALPHA)
            for r in range(5, 0, -1):
                pygame.draw.ellipse(halo, (255, 255, 255, int(26 * (6 - r) * self.alpha * flicker)), (6 - r, 4 - r * 3 // 4, r * 2 + 1, r * 3 // 2 + 1))
            surface.blit(halo, (cx - 6, cy - 4))
            pygame.draw.rect(surface, (255, 250, 240), (cx - 1, cy - 1, 3, 2))


_vignette: pygame.Surface | None = None


def draw_danger_vignette(surface: pygame.Surface, danger: float, t: float) -> None:
    """Czerwone, pulsujące zaciemnienie krawędzi, gdy zjawa jest blisko."""
    global _vignette
    if danger <= 0.02:
        return
    if _vignette is None:
        _vignette = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for i in range(40):
            alpha = int(150 * (1 - i / 40) ** 2)
            pygame.draw.rect(_vignette, (110, 0, 0, alpha), (i * 2, i, WIDTH - i * 4, HEIGHT - i * 2), 2)
    pulse = 0.65 + 0.35 * math.sin(t * (4 + 6 * danger))
    veil = _vignette.copy()
    veil.set_alpha(int(255 * min(1.0, danger * 1.2) * pulse))
    surface.blit(veil, (0, 0))


# --- jumpscare --------------------------------------------------------------------------------

_scare_sound = None


def _make_scare_sound():
    """Syntezowany dźwięk (huk + narastający wrzask + szum), gdy brak assets/audio/jumpscare.ogg|wav."""
    for ext in ("ogg", "wav"):
        path = ASSETS_DIR / "audio" / f"jumpscare.{ext}"
        if path.exists():
            return pygame.mixer.Sound(str(path))
    rate = 22050
    rng = random.Random(3)
    data = array("h")
    phase = 0.0
    for i in range(int(rate * 1.7)):
        t = i / rate
        boom = math.sin(2 * math.pi * 55 * t) * math.exp(-t * 7) * 0.9
        freq = 220 + 900 * min(t, 1.0) + 40 * math.sin(t * 38)
        phase += freq / rate
        saw = (phase % 1.0) * 2 - 1
        env = min(1.0, t / 0.03) * math.exp(-max(0.0, t - 0.9) * 3.2)
        noise = rng.uniform(-1, 1) * 0.35 * env
        value = max(-1.0, min(1.0, boom + 0.42 * saw * env + noise))
        data.append(int(value * 30000))
    return pygame.mixer.Sound(buffer=struct.pack(f"<{len(data)}h", *data))


def play_scare_sound() -> None:
    global _scare_sound
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(22050, -16, 1, 512)
        if _scare_sound is None:
            _scare_sound = _make_scare_sound()
        _scare_sound.set_volume(0.9)
        _scare_sound.play()
    except pygame.error:
        pass  # brak karty dźwiękowej = cisza, gra działa dalej


class Jumpscare:
    """Pełnoekranowy jumpscare: czarny błysk, oczy, twarz zjawy z drganiem, aberracją kolorów i zakłóceniami."""

    DURATION = 2.7
    EYES_END = 0.28
    FACE_END = 2.05

    def __init__(self):
        self.t = 0.0
        self.rng = random.Random()
        self.frozen: pygame.Surface | None = None
        base = assets.image("zjawa_jumpscare", (WIDTH, HEIGHT), (20, 0, 0), "zjawa")
        self.channels = []
        for color in ((255, 0, 0), (0, 255, 0), (0, 0, 255)):
            layer = base.copy().convert()
            layer.fill(color, special_flags=pygame.BLEND_RGB_MULT)
            self.channels.append(layer)
        self.scanlines = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for y in range(0, HEIGHT, 3):
            pygame.draw.line(self.scanlines, (0, 0, 0, 80), (0, y), (WIDTH, y))
        play_scare_sound()

    @property
    def finished(self) -> bool:
        return self.t >= self.DURATION

    def update(self, dt: float) -> None:
        self.t += dt

    def _shake(self, amount: float) -> tuple[int, int]:
        return int(self.rng.uniform(-amount, amount)), int(self.rng.uniform(-amount, amount))

    def draw(self, surface: pygame.Surface) -> None:
        if self.frozen is None:
            self.frozen = surface.copy()  # ostatnia klatka gry tuż przed złapaniem
        t = self.t
        surface.fill((0, 0, 0))
        if t < self.EYES_END:  # zamrożona gra gaśnie, widać drgania i rosnące oczy
            k = t / self.EYES_END
            dx, dy = self._shake(6 * k)
            dark = self.frozen.copy()
            dark.set_alpha(int(255 * (1 - k)))
            surface.blit(dark, (dx, dy))
            r = int(2 + 22 * k * k)
            for ex in (WIDTH // 2 - 26, WIDTH // 2 + 26):
                pygame.draw.ellipse(surface, (255, 245, 235), (ex - r // 2, HEIGHT // 2 - 28 - r // 3, r, max(2, r * 2 // 3)))
            return
        if t >= self.FACE_END:  # końcówka: zacinające się błyski i czerń
            if self.rng.random() < 0.35 * (1 - (t - self.FACE_END) / (self.DURATION - self.FACE_END)):
                self._draw_face(surface, 1.4, 3)
            return
        self._draw_face(surface, 1.0 + 0.2 * min(1.0, (t - self.EYES_END) / 0.25) + 0.07 * (t - self.EYES_END), 12)
        # czerwony błysk na początku i pulsujące zabarwienie
        flash = max(0.0, 1 - (t - self.EYES_END) / 0.25)
        pulse = 0.5 + 0.5 * math.sin(t * 40)
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((200, 0, 0, int(150 * flash + 40 * pulse)))
        surface.blit(veil, (0, 0))

    def _draw_face(self, surface: pygame.Surface, zoom: float, shake: float) -> None:
        w, h = int(WIDTH * zoom), int(HEIGHT * zoom)
        sx, sy = self._shake(shake)
        split = self.rng.choice((2, 3, 4)) if self.rng.random() < 0.8 else 8  # aberracja chromatyczna
        for i, layer in enumerate(self.channels):
            scaled = pygame.transform.scale(layer, (w, h))
            surface.blit(scaled, ((WIDTH - w) // 2 + sx + (i - 1) * split, (HEIGHT - h) // 2 + sy), special_flags=pygame.BLEND_RGB_ADD)
        for _ in range(6):  # pasy przesunięte w poziomie (zakłócenia obrazu)
            y = self.rng.randrange(0, HEIGHT - 16)
            band = pygame.Rect(0, y, WIDTH, self.rng.randrange(3, 16))
            slice_ = surface.subsurface(band).copy()
            surface.blit(slice_, (self.rng.randint(-24, 24), y))
        for _ in range(260):  # ziarno
            c = self.rng.randrange(0, 120)
            surface.set_at((self.rng.randrange(WIDTH), self.rng.randrange(HEIGHT)), (c, c, c))
        surface.blit(self.scanlines, (0, 0))  # linie skanowania
