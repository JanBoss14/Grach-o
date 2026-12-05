"""Ładowanie grafik z assets/. Brak pliku = prostokąt zastępczy, nigdy wyjątek.

Plik szukamy po nazwie (bez rozszerzenia) w assets/images, sprites, ui, np. "bg_klatka" -> assets/images/bg_klatka.png.
Jeśli rozmiar pliku różni się od oczekiwanego, obraz jest przeskalowany (można wkleić duży obraz bez obróbki).
F5 w grze czyści cache i wczytuje pliki od nowa.
"""
import io
import subprocess

import pygame

from .config import ASSETS_DIR

SEARCH_DIRS = ("images", "sprites", "ui")
LETTER_SPACING = 1
_cache: dict = {}
_fonts: dict = {}
_audio_cache: dict = {}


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
    _audio_cache.clear()


def sound(name: str):
    """Wczytuje dźwięk z assets/audio; brak pliku lub urządzenia audio oznacza ciszę."""
    if name not in _audio_cache:
        path = next(
            (
                candidate
                for extension in (".ogg", ".mp3", ".wav")
                if (candidate := ASSETS_DIR / "audio" / f"{name}{extension}").is_file()
            ),
            None,
        )
        if path is None:
            _audio_cache[name] = None
        else:
            try:
                if not pygame.mixer.get_init():
                    pygame.mixer.init()
                _audio_cache[name] = pygame.mixer.Sound(str(path))
            except (pygame.error, OSError):
                _audio_cache[name] = None
    return _audio_cache[name]


def load_music(name: str) -> bool:
    """Ładuje ścieżkę muzyczną przez dedykowany kanał pygame; brak pliku oznacza ciszę."""
    path = next(
        (
            candidate
            for extension in (".ogg", ".mp3", ".wav")
            if (candidate := ASSETS_DIR / "audio" / f"{name}{extension}").is_file()
        ),
        None,
    )
    if path is None:
        return False
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(str(path))
        return True
    except (pygame.error, OSError):
        return False


def _font_path():
    """assets/fonts/main.ttf (docelowo pikselowy), a bez niego czcionka systemowa z polskimi znakami."""
    ttf = ASSETS_DIR / "fonts" / "main.ttf"
    if ttf.exists():
        return str(ttf), False
    return pygame.font.match_font("arial,helvetica,dejavusans,liberationsans,verdana"), True


def font(size: int = 10) -> pygame.font.Font:
    if size not in _fonts:
        path, _ = _font_path()
        _fonts[size] = pygame.font.Font(path, size)  # path=None -> domyślna czcionka pygame
    return _fonts[size]


def text_width(string: str, font_obj: pygame.font.Font) -> int:
    width = sum(font_obj.size(character)[0] for character in string)
    return width + sum(
        LETTER_SPACING
        for current, following in zip(string, string[1:])
        if not current.isspace() and not following.isspace()
    )


def render_spaced_text(font_obj: pygame.font.Font, string: str, color) -> pygame.Surface:
    glyphs = [font_obj.render(character, False, color) for character in string]
    if not glyphs:
        return font_obj.render(string, False, color)

    width = text_width(string, font_obj)
    height = max(glyph.get_height() for glyph in glyphs)
    result = pygame.Surface((max(1, width), height), pygame.SRCALPHA)
    x = 0
    for index, (character, glyph) in enumerate(zip(string, glyphs)):
        result.blit(glyph, (x, 0))
        x += glyph.get_width()
        if (
            index + 1 < len(string)
            and not character.isspace()
            and not string[index + 1].isspace()
        ):
            x += LETTER_SPACING
    return result


def text(string: str, color=(230, 230, 230), size: int = 10, outline=(0, 0, 0)) -> pygame.Surface:
    key = ("text", string, color, size, outline)
    if key not in _cache:
        base = render_spaced_text(font(size), string, color)
        if outline:
            shadow = render_spaced_text(font(size), string, outline)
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
        for label_size in range(min(14, size[1] - 4), 7, -1):
            txt = text(label, size=label_size)
            if txt.get_width() <= size[0] - 4 and txt.get_height() <= size[1] - 4:
                break
        else:
            return surf

        label_y = (size[1] - txt.get_height()) // 2
        plaque = pygame.Rect(1, label_y - 2, size[0] - 2, txt.get_height() + 4)
        pygame.draw.rect(surf, (24, 20, 24), plaque)
        surf.blit(txt, ((size[0] - txt.get_width()) // 2, label_y))
    return surf


def _load(path) -> pygame.Surface:
    """Wczytuje PNG; konwersja do formatu okna tylko, gdy okno już istnieje (testy bez okna też działają)."""
    img = pygame.image.load(path)
    return img.convert_alpha() if pygame.display.get_surface() else img


def _fit(img: pygame.Surface, size) -> pygame.Surface:
    if img.get_size() == size:
        return img
    shrink = img.get_width() > size[0] or img.get_height() > size[1]
    return pygame.transform.smoothscale(img, size) if shrink else pygame.transform.scale(img, size)


def image(name: str, size, color=(90, 90, 90), label: str | None = None) -> pygame.Surface:
    """Obraz o rozmiarze `size`; z pliku, a jeśli go nie ma, prostokąt zastępczy."""
    key = ("img", name, tuple(size), tuple(color), label)
    if key not in _cache:
        path = find(name)
        if path:
            _cache[key] = _fit(_load(path), tuple(size))
        else:
            _cache[key] = _placeholder(tuple(size), color, label)
    return _cache[key]


def frames(name: str, cell, count: int, color=(90, 90, 90), label: str | None = None) -> list[pygame.Surface]:
    """Klatki z arkusza w jednym wierszu (cell = (szer, wys)); bez pliku: `count` razy prostokąt."""
    key = ("frames", name, tuple(cell), count, tuple(color), label)
    if key not in _cache:
        path = find(name)
        if path:
            sheet = _fit(_load(path), (cell[0] * count, cell[1]))
            _cache[key] = [sheet.subsurface((i * cell[0], 0, cell[0], cell[1])).copy() for i in range(count)]
        else:
            _cache[key] = [_placeholder(tuple(cell), color, label)] * count
    return _cache[key]


def component_frames(name: str, cell, count: int, color=(90, 90, 90), label: str | None = None) -> list[pygame.Surface]:
    """Klatki z osobnych sylwetek na przezroczystym obrazie, uporządkowane od lewej do prawej."""
    key = ("component_frames", name, tuple(cell), count, tuple(color), label)
    if key not in _cache:
        path = find(name)
        if path:
            sheet = _load(path)
            components = pygame.mask.from_surface(sheet).connected_components()
            rects = sorted((component.get_bounding_rects()[0] for component in components), key=lambda rect: rect.centerx)
            if len(rects) == count:
                result = []
                for rect in rects:
                    frame = sheet.subsurface(rect).copy()
                    scale = min(cell[0] / frame.get_width(), cell[1] / frame.get_height())
                    size = (
                        max(1, round(frame.get_width() * scale)),
                        max(1, round(frame.get_height() * scale)),
                    )
                    frame = _fit(frame, size)
                    canvas = pygame.Surface(tuple(cell), pygame.SRCALPHA)
                    canvas.blit(frame, ((cell[0] - size[0]) // 2, cell[1] - size[1]))
                    result.append(canvas)
                _cache[key] = result
            else:
                _cache[key] = [_placeholder(tuple(cell), color, label)] * count
        else:
            _cache[key] = [_placeholder(tuple(cell), color, label)] * count
    return _cache[key]


def component_images(name: str, min_component_area: int = 1) -> list[pygame.Surface]:
    """Wycina połączone sylwetki z przezroczystego arkusza, od lewej do prawej."""
    key = ("component_images", name, min_component_area)
    if key not in _cache:
        path = find(name)
        if path:
            sheet = _load(path)
            components = pygame.mask.from_surface(sheet).connected_components()
            rects = [component.get_bounding_rects()[0] for component in components]
            rects = [rect for rect in rects if rect.width * rect.height >= min_component_area]
            rects.sort(key=lambda rect: rect.centerx)
            _cache[key] = [sheet.subsurface(rect).copy() for rect in rects]
        else:
            _cache[key] = []
    return _cache[key]


class VideoPlayback:
    """Dekoduje film klatka po klatce, bez wczytywania całego pliku do pamięci."""

    def __init__(self, path, size):
        self.frame: pygame.Surface | None = None
        self.finished = False
        self._size = tuple(size)
        self._reader = None
        self._audio_sound = None
        self._audio_channel = None
        self._audio_started = False
        self._frame_duration = 0.0
        self._elapsed = 0.0
        if not path.is_file():
            self.finished = True
            return

        try:
            import imageio_ffmpeg

            self._reader = imageio_ffmpeg.read_frames(str(path), pix_fmt="rgb24")
            metadata = next(self._reader)
            self._source_size = tuple(metadata["size"])
            self._frame_duration = 1.0 / max(float(metadata["fps"]), 1.0)
            self._read_next()
            if not self.finished:
                self._start_audio(path)
        except Exception:
            self.finished = True
            self.close()

    def _start_audio(self, path) -> None:
        try:
            import imageio_ffmpeg

            if not pygame.mixer.get_init():
                pygame.mixer.init()
            audio = subprocess.run(
                [
                    imageio_ffmpeg.get_ffmpeg_exe(),
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-i",
                    str(path),
                    "-map",
                    "0:a:0",
                    "-vn",
                    "-f",
                    "wav",
                    "-acodec",
                    "pcm_s16le",
                    "-ac",
                    "2",
                    "-ar",
                    "44100",
                    "pipe:1",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ).stdout
            if not audio:
                return
            self._audio_sound = pygame.mixer.Sound(io.BytesIO(audio))
            self._audio_channel = self._audio_sound.play()
            self._audio_started = self._audio_channel is not None
        except Exception:
            self._audio_sound = None
            self._audio_channel = None

    def _read_next(self) -> bool:
        try:
            raw_frame = next(self._reader)
            source = pygame.image.frombuffer(raw_frame, self._source_size, "RGB")
            self.frame = pygame.transform.smoothscale(source, self._size)
            return True
        except StopIteration:
            self.finished = True
        except Exception:
            self.finished = True
        self.close()
        return False

    def update(self, dt: float) -> None:
        if self.finished:
            return
        self._elapsed += max(0.0, dt)
        while self._elapsed >= self._frame_duration:
            self._elapsed -= self._frame_duration
            if not self._read_next():
                return

    def close(self) -> None:
        if self._audio_started:
            try:
                self._audio_channel.stop()
            except Exception:
                pass
            self._audio_started = False
        self._audio_channel = None
        self._audio_sound = None
        reader, self._reader = self._reader, None
        if reader is not None:
            try:
                reader.close()
            except Exception:
                pass


def open_video(name: str, size) -> VideoPlayback:
    """Otwiera film z assets/images; brak filmu lub dekodera kończy się bez wyjątku."""
    return VideoPlayback(ASSETS_DIR / "images" / name, size)
