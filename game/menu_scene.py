"""Ekran początkowy po filmie: prawie czarny, opcje widać dopiero po podświetleniu."""
import json
import math
import random

import pygame

from .engine import assets
from .engine.config import DATA_DIR, HEIGHT, WIDTH
from .engine.scene import Scene
from .play_scene import PlayScene

UNSELECTED_OPTION_COLOR = (34, 30, 30)  # kolor nieaktywnej opcji (ledwo widoczny)
SELECTED_OPTION_COLOR = (205, 185, 160)  # kolor podświetlonej opcji
CLICK_FLASH_COLOR = (255, 90, 70)  # błysk po kliknięciu
BLOOD_COLOR = (150, 20, 20)
OPTION_START_Y = 148
OPTION_SPACING = 26
CLICK_TIME = 0.45  # s, animacja kliknięcia przed wykonaniem akcji
FADE_TIME = 0.9  # s, ściemnienie przy starcie / wyjściu
TITLE_FADE_IN = 3.0
FLICKER_PEAK = 150  # jasność tytułu w szczycie błysku (zwykle 52)


def _lerp(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def _glow_surface() -> pygame.Surface:
    """Bardzo słaba, czerwonawa poświata za menu (żeby tło nie było płaską czernią)."""
    surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for r in range(150, 0, -6):
        alpha = int(10 * (1 - r / 150))
        pygame.draw.ellipse(surf, (120, 30, 20, alpha), (WIDTH // 2 - r * 1.4, HEIGHT // 2 - r * 0.8, r * 2.8, r * 1.6))
    return surf


def _eye_glow() -> pygame.Surface:
    surf = pygame.Surface((14, 10), pygame.SRCALPHA)
    for r in range(6, 0, -1):
        pygame.draw.ellipse(surf, (255, 255, 255, 14 * (7 - r) // 2), (7 - r, 5 - r * 2 // 3, r * 2, r * 4 // 3 + 1))
    return surf


class MenuScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.menu_data = json.loads((DATA_DIR / "menu_pl.json").read_text(encoding="utf-8"))
        self.options = self.menu_data["items"]
        self.glow = [0.0] * len(self.options)  # 0 = zgaszona, 1 = podświetlona
        self.selected = 0
        self.t = 0.0
        self.mode = "menu"  # menu | authors
        self.mode_t = 0.0  # czas od wejścia w tryb (animacja napisów)
        self.click_idx: int | None = None
        self.click_t = 0.0
        self.fade_out = None  # {"t": 0.0, "then": "start"|"quit"}
        self.flash = 0.0
        self.title_flicker = 0.0
        self.next_flicker = random.uniform(2, 5)
        self.mouse_prev = (False, (-1, -1))
        self.rng = random.Random(7)
        self.dust = [
            [self.rng.uniform(0, WIDTH), self.rng.uniform(0, HEIGHT), self.rng.uniform(2, 9), self.rng.uniform(14, 40)]
            for _ in range(36)
        ]
        self.bg = assets.image("Solid Black Screen", (WIDTH, HEIGHT), (0, 0, 0))
        self.vignette = _glow_surface()
        self.eyes: list[dict] = []
        self.next_eyes = 3.0
        self.eye_glow = _eye_glow()
        audio = getattr(self.app, "audio", None)
        if audio:
            audio.set_ambience("menu")

    # --- pomocnicze ---------------------------------------------------------------------------

    def _option_label(self, index: int) -> str:
        return self.options[index]["label"]

    def _text(self, string: str, color, size: int) -> pygame.Surface:
        return assets.text(string, color, size, None)

    def _option_rect(self, index: int) -> pygame.Rect:
        surf = self._text(self._option_label(index), SELECTED_OPTION_COLOR, 14)
        rect = surf.get_rect(center=(WIDTH // 2, OPTION_START_Y + index * OPTION_SPACING))
        return rect.inflate(60, 10)

    def _activate(self, index: int) -> None:
        if self.click_idx is not None or self.fade_out:
            return
        self.click_idx = index
        self.click_t = 0.0
        self.flash = 1.0
        self.app.bus.emit("ui_select")

    def _run_action(self, index: int) -> None:
        action = self.options[index]["id"]
        self.click_idx = None
        if action == "start":
            self.fade_out = {"t": 0.0, "then": "start"}
        elif action == "quit":
            self.fade_out = {"t": 0.0, "then": "quit"}
        elif action == "authors":
            self.mode, self.mode_t = "authors", 0.0

    def _back_to_menu(self) -> None:
        self.mode, self.mode_t = "menu", 0.0
        self.app.bus.emit("ui_tick")

    def on_escape(self) -> bool:
        if self.mode == "authors":
            self._back_to_menu()
            return False
        return True

    # --- pętla --------------------------------------------------------------------------------

    def update(self, dt: float) -> None:
        inp = self.app.input
        self.t += dt
        self.mode_t += dt
        self.flash = max(0.0, self.flash - dt * 3.5)

        self.next_flicker -= dt
        if self.next_flicker <= 0:
            self.title_flicker = 0.4
            self.next_flicker = random.uniform(1.8, 4.2)
        self.title_flicker = max(0.0, self.title_flicker - dt)

        for p in self.dust:  # powolny dryf pyłu
            p[1] -= p[2] * dt
            p[0] += math.sin(self.t * 0.4 + p[3]) * 6 * dt
            if p[1] < -2:
                p[0], p[1] = self.rng.uniform(0, WIDTH), HEIGHT + 2

        mouse_down = pygame.mouse.get_pressed()[0]
        mouse_pos = pygame.mouse.get_pos()
        clicked = mouse_down and not self.mouse_prev[0]
        moved = mouse_pos != self.mouse_prev[1]
        self.mouse_prev = (mouse_down, mouse_pos)
        self._update_eyes(dt)

        if self.fade_out:
            self.fade_out["t"] += dt
            if self.fade_out["t"] >= FADE_TIME:
                if self.fade_out["then"] == "start":
                    self.app.scene = PlayScene(self.app)
                else:
                    self.app.running = False
            self._update_glow(dt)
            return

        if self.click_idx is not None:
            self.click_t += dt
            if self.click_t >= CLICK_TIME:
                self._run_action(self.click_idx)
            self._update_glow(dt)
            return

        confirm = inp.pressed("interact") or inp.pressed("puzzle_confirm")
        selected_before = self.selected

        if self.mode == "authors":
            if confirm or clicked:
                self._back_to_menu()
        else:
            if inp.pressed("up"):
                self.selected = (self.selected - 1) % len(self.options)
            if inp.pressed("down"):
                self.selected = (self.selected + 1) % len(self.options)
            if moved or clicked:
                for index in range(len(self.options)):
                    if self._option_rect(index).collidepoint(mouse_pos):
                        self.selected = index
                        if clicked:
                            self._activate(index)
            if confirm:
                self._activate(self.selected)
        if self.selected != selected_before:
            self.app.bus.emit("ui_move")
        self._update_glow(dt)

    def _update_eyes(self, dt: float) -> None:
        """Para białych oczu pojawia się w ciemności, powoli płynie w bok, mruga i gaśnie."""
        self.next_eyes -= dt
        if self.next_eyes <= 0 and len(self.eyes) < 2:
            side = self.rng.choice((-1, 1))
            life = self.rng.uniform(3.0, 5.5)
            self.eyes.append(
                {
                    "x": self.rng.uniform(40, WIDTH - 40),
                    "y": self.rng.uniform(25, HEIGHT - 40),
                    "vx": side * self.rng.uniform(10, 22),
                    "life": life,
                    "age": 0.0,
                    "gap": self.rng.uniform(5, 8),
                    "blink_at": self.rng.uniform(1.0, life - 1.0),
                }
            )
            self.next_eyes = self.rng.uniform(3.5, 8.0)
        for eye in self.eyes:
            eye["age"] += dt
            eye["x"] += eye["vx"] * dt
        self.eyes = [e for e in self.eyes if e["age"] < e["life"]]

    def _draw_eyes(self, surface: pygame.Surface) -> None:
        for eye in self.eyes:
            age, life = eye["age"], eye["life"]
            fade = min(1.0, age / 0.5, (life - age) / 0.7)
            blink = abs(age - eye["blink_at"])
            open_k = 1.0 if blink > 0.18 else blink / 0.18  # szybkie mrugnięcie
            alpha = int(235 * max(0.0, fade))
            h = max(1, int(3 * open_k))
            for side in (-1, 1):
                cx = int(eye["x"] + side * eye["gap"] / 2)
                cy = int(eye["y"])
                halo = self.eye_glow.copy()
                halo.set_alpha(int(alpha * 0.7))
                surface.blit(halo, (cx - 7, cy - 5))
                eye_surf = pygame.Surface((5, h), pygame.SRCALPHA)
                pygame.draw.ellipse(eye_surf, (240, 240, 235, alpha), eye_surf.get_rect())
                surface.blit(eye_surf, (cx - 2, cy - h // 2))

    def _update_glow(self, dt: float) -> None:
        for i in range(len(self.glow)):
            target = 1.0 if (i == self.selected and self.mode == "menu") else 0.0
            self.glow[i] += (target - self.glow[i]) * min(1.0, dt * 7)

    # --- rysowanie ----------------------------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.bg, (0, 0))
        surface.blit(self.vignette, (0, 0))
        for x, y, _, shade in self.dust:
            surface.set_at((int(x) % WIDTH, int(y) % HEIGHT), (int(shade), int(shade * 0.9), int(shade * 0.85)))

        self._draw_eyes(surface)
        if self.mode == "menu":
            self._draw_menu(surface)
        else:
            self._draw_authors(surface)

        if self.flash > 0:
            veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            veil.fill((*BLOOD_COLOR, int(70 * self.flash)))
            surface.blit(veil, (0, 0))
        if self.fade_out:
            k = min(1.0, self.fade_out["t"] / FADE_TIME)
            veil = pygame.Surface((WIDTH, HEIGHT))
            veil.set_alpha(int(255 * k))
            surface.blit(veil, (0, 0))  # czarna zasłona
        if self.t < 1.2:  # wejście z czerni
            veil = pygame.Surface((WIDTH, HEIGHT))
            veil.set_alpha(int(255 * (1 - self.t / 1.2)))
            surface.blit(veil, (0, 0))

    def _draw_menu(self, surface: pygame.Surface) -> None:
        # tytuł: wyłania się z ciemności, czasem mruga
        k = min(1.0, max(0.0, (self.t - 0.8) / TITLE_FADE_IN))
        level = 52 * k
        if self.title_flicker > 0:  # błysk: tytuł na ułamek sekundy rozjaśnia się, na przemian z przygaszeniem
            burst = abs(math.sin(self.title_flicker * 28))
            level = level * 0.5 + (FLICKER_PEAK - level * 0.5) * burst * (self.title_flicker / 0.4) ** 0.5
        title = self._text(self.menu_data["title"], (int(level * 1.1), int(level * 0.9), int(level * 0.85)), 16)
        surface.blit(title, title.get_rect(center=(WIDTH // 2, 74)))

        for index in range(len(self.options)):
            glow = round(self.glow[index] * 10) / 10  # kwantyzacja = mały cache tekstów
            color = _lerp(UNSELECTED_OPTION_COLOR, SELECTED_OPTION_COLOR, glow)
            cx = WIDTH // 2
            cy = OPTION_START_Y + index * OPTION_SPACING
            if self.click_idx == index:  # animacja kliknięcia: drżenie i błysk
                shake = int(self.rng.uniform(-2, 2) * (1 - self.click_t / CLICK_TIME) * 2)
                cx += shake
                color = CLICK_FLASH_COLOR if int(self.click_t * 30) % 2 == 0 else (255, 235, 220)
            elif index == self.selected and glow > 0.5:
                pulse = 0.5 + 0.5 * math.sin(self.t * 3)
                color = _lerp(color, (230, 200, 170), round(pulse * 0.4, 1))
            text = self._text(self._option_label(index), color, 14)
            rect = text.get_rect(center=(cx, cy))
            surface.blit(text, rect)
            if self.glow[index] > 0.05:  # krwawa kreska rosnąca pod wybraną opcją
                width = int((rect.width + 24) * self.glow[index])
                line = pygame.Rect(cx - width // 2, rect.bottom + 2, width, 1)
                pygame.draw.rect(surface, _lerp((0, 0, 0), BLOOD_COLOR, self.glow[index]), line)
                dot = int(3 * self.glow[index])
                pygame.draw.rect(surface, BLOOD_COLOR, (rect.left - 12, cy - dot // 2, dot, dot))

        hint = self._text(self.menu_data["hint"], (26, 24, 24), 9)
        surface.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 16)))

    def _draw_authors(self, surface: pygame.Surface) -> None:
        def fade(delay):
            return min(1.0, max(0.0, (self.mode_t - delay) / 0.8))

        head = self._text(self.menu_data["authors_title"], _lerp((0, 0, 0), SELECTED_OPTION_COLOR, fade(0.0)), 16)
        surface.blit(head, head.get_rect(center=(WIDTH // 2, 62)))
        y = 108
        for i, row in enumerate(self.menu_data["credits"]):
            f = fade(0.5 + i * 0.4)
            if row.get("role"):  # rola jest opcjonalna
                role = self._text(row["role"], _lerp((0, 0, 0), (110, 100, 95), f), 10)
                surface.blit(role, role.get_rect(center=(WIDTH // 2, y)))
                y += 14
            name = self._text(row["name"], _lerp((0, 0, 0), SELECTED_OPTION_COLOR, f), 13)
            surface.blit(name, name.get_rect(center=(WIDTH // 2, y)))
            y += 28
        back = self._text(self.menu_data["authors_back"], _lerp((0, 0, 0), (90, 80, 75), fade(2.2)), 11)
        pulse = 0.6 + 0.4 * math.sin(self.t * 3)
        back.set_alpha(int(255 * pulse))
        surface.blit(back, back.get_rect(center=(WIDTH // 2, HEIGHT - 22)))
