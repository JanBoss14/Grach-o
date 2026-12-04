"""Ładowanie grafik z assets/. Brak pliku = prostokąt zastępczy, nigdy wyjątek.

Plik szukamy po nazwie (bez rozszerzenia) w assets/images, sprites, ui, np. "bg_klatka" -> assets/images/bg_klatka.png.
Jeśli rozmiar pliku różni się od oczekiwanego, obraz jest przeskalowany (można wkleić duży obraz bez obróbki).
F5 w grze czyści cache i wczytuje pliki od nowa.
"""
import pygame

from .config import ASSETS_DIR

SEARCH_DIRS = ("images", "sprites", "ui")
_cache: dict = {}
_fonts: dict = {}


def find(name: str):
    for d in SEARCH_DIRS:
        path = ASSETS_DIR / d / f"{name}.png"
        if path.exists():
            return path
    return None


def exists(name: str) -> bool:
    return find(name) is not None


def reload() -> None:
    _cache.clear()
    _fonts.clear()


def font(size: int = 10) -> pygame.font.Font:
    if size not in _fonts:
        ttf = ASSETS_DIR / "fonts" / "main.ttf"
        _fonts[size] = pygame.font.Font(str(ttf) if ttf.exists() else None, size)
    return _fonts[size]


def text(string: str, color=(230, 230, 230), size: int = 10, outline=(0, 0, 0)) -> pygame.Surface:
    key = ("text", string, color, size, outline)
    if key not in _cache:
        base = font(size).render(string, False, color)
        if outline:
            shadow = font(size).render(string, False, outline)
            surf = pygame.Surface((base.get_width() + 2, base.get_height() + 2), pygame.SRCALPHA)
            for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 2)):
                surf.blit(shadow, (dx, dy))
            surf.blit(base, (1, 1))
            base = surf
        _cache[key] = base
    return _cache[key]


def _placeholder(size, color, label) -> pygame.Surface:
    surf = pygame.Surface(size, pygame.SRCALPHA)
    surf.fill((*color, 255))
    pygame.draw.rect(surf, (255, 255, 255), surf.get_rect(), 1)
    if label:
        txt = text(label, size=10)
        if txt.get_width() <= size[0] and txt.get_height() <= size[1]:
            surf.blit(txt, ((size[0] - txt.get_width()) // 2, 2))
    return surf


def _fit(img: pygame.Surface, size) -> pygame.Surface:
    if img.get_size() == size:
        return img
    shrink = img.get_width() > size[0] or img.get_height() > size[1]
    return pygame.transform.smoothscale(img, size) if shrink else pygame.transform.scale(img, size)


def image(name: str, size, color=(90, 90, 90), label: str | None = None) -> pygame.Surface:
    """Obraz o rozmiarze `size`; z pliku, a jeśli go nie ma, prostokąt zastępczy."""
    key = ("img", name, tuple(size))
    if key not in _cache:
        path = find(name)
        if path:
            _cache[key] = _fit(pygame.image.load(path).convert_alpha(), tuple(size))
        else:
            _cache[key] = _placeholder(tuple(size), color, label)
    return _cache[key]


def frames(name: str, cell, count: int, color=(90, 90, 90), label: str | None = None) -> list[pygame.Surface]:
    """Klatki z arkusza w jednym wierszu (cell = (szer, wys)); bez pliku: `count` razy prostokąt."""
    key = ("frames", name, tuple(cell), count)
    if key not in _cache:
        path = find(name)
        if path:
            sheet = _fit(pygame.image.load(path).convert_alpha(), (cell[0] * count, cell[1]))
            _cache[key] = [sheet.subsurface((i * cell[0], 0, cell[0], cell[1])).copy() for i in range(count)]
        else:
            _cache[key] = [_placeholder(tuple(cell), color, label)] * count
    return _cache[key]
