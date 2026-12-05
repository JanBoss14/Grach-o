import pygame

from ..engine import assets
from ..engine.config import HEIGHT, WIDTH
from ..engine.state import GameState
from ..world.loader import Content
from .textwrap import wrap_text

TARGET_PROMPT_SIZE = 10
TARGET_PROMPT_MARGIN = 6
TARGET_PROMPT_GAP = 3
TARGET_PROMPT_LINE_GAP = 2
NOTEBOOK_ICON_SIZE = (24, 24)


def get_control_hints(texts: dict, state: GameState, target, hiding: bool = False) -> list[str]:
    controls = {
        part.split(" ", 1)[0]: part
        for part in texts["controls"].split("  ")
    }
    hints = [controls["A/D"]]
    if target:
        hints.append(controls["E"])
    if "flashlight" in state.inventory and state.battery > 0:
        hints.append(controls["F"])
    can_hide = hiding or (target and target[0] == "object" and (target[1].type == "hide" or getattr(target[1], "hideable", False)))
    if can_hide:
        verb = texts["verbs"]["hide_out" if hiding else "hide_in"]
        hints.append(f"H {verb}")
    if state.notes:
        hints.append(controls["Tab"])
    return hints


def draw_target_prompt(surface: pygame.Surface, text: str, target_rect: pygame.Rect, cam_x: int) -> None:
    font = assets.font(TARGET_PROMPT_SIZE)
    max_width = WIDTH - TARGET_PROMPT_MARGIN * 2
    content_width = max_width - 2  # obrys tekstu zajmuje po jednym pikselu z każdej strony
    lines = wrap_text(text, TARGET_PROMPT_SIZE, content_width, font)
    wrapped_lines = []
    for line in lines:
        if assets.text_width(line, font) <= content_width:
            wrapped_lines.append(line)
            continue
        part = ""
        for character in line:
            candidate = part + character
            if part and assets.text_width(candidate, font) > content_width:
                wrapped_lines.append(part)
                part = character
            else:
                part = candidate
        if part:
            wrapped_lines.append(part)

    labels = [assets.text(line, size=TARGET_PROMPT_SIZE) for line in wrapped_lines]
    label_width = max(label.get_width() for label in labels)
    label_height = sum(label.get_height() for label in labels) + TARGET_PROMPT_LINE_GAP * (len(labels) - 1)
    anchor_x = target_rect.centerx - cam_x
    x = max(
        TARGET_PROMPT_MARGIN,
        min(anchor_x - label_width // 2, WIDTH - TARGET_PROMPT_MARGIN - label_width),
    )
    y = target_rect.top - TARGET_PROMPT_GAP - label_height
    if y < TARGET_PROMPT_MARGIN:
        y = target_rect.bottom + TARGET_PROMPT_GAP
    y = max(TARGET_PROMPT_MARGIN, min(y, HEIGHT - TARGET_PROMPT_MARGIN - label_height))

    for label in labels:
        surface.blit(label, (x + (label_width - label.get_width()) // 2, y))
        y += label.get_height() + TARGET_PROMPT_LINE_GAP


def draw_hud(
    surface: pygame.Surface,
    state: GameState,
    content: Content,
    room_name: str,
    controls: list[str],
) -> None:
    texts = content.texts
    surface.blit(assets.text(room_name, size=10), (6, 6))
    inventory_icon = assets.image("plecak_ekwipunek", (24, 24))
    surface.blit(inventory_icon, (6, 20))
    inventory_hint = assets.text("[I] Ekwipunek", (170, 170, 170), 9)
    surface.blit(inventory_hint, (34, 24))

    if "flashlight" in state.inventory:
        battery = assets.text(f"Latarka: {state.battery:.0f}%", (220, 205, 150), 9)
        surface.blit(battery, (34, 35))

    notebook_icon = assets.image("notatnik", NOTEBOOK_ICON_SIZE)
    notebook_x = WIDTH - NOTEBOOK_ICON_SIZE[0] - 6
    surface.blit(notebook_icon, (notebook_x, 4))
    notes_count = len(set(state.notes).intersection(content.notes))
    counter = assets.text(f"{notes_count}/{len(content.notes)}", (170, 170, 170), 9)
    surface.blit(counter, (notebook_x - counter.get_width() - 5, 12))

    x = 6
    for hint in controls:
        label = assets.text(hint, (150, 150, 150), 10)
        surface.blit(label, (x, HEIGHT - 14))
        x += label.get_width() + 8
