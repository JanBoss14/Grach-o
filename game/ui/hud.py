import pygame

from ..engine import assets
from ..engine.config import HEIGHT, WIDTH
from ..engine.state import GameState
from ..world.loader import Content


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


def draw_hud(
    surface: pygame.Surface,
    state: GameState,
    content: Content,
    room_name: str,
    controls: list[str],
) -> None:
    texts = content.texts
    surface.blit(assets.text(room_name, size=10), (6, 6))

    if "flashlight" in state.inventory:
        battery = assets.text(f"Latarka: {state.battery:.0f}%", (220, 205, 150), 10)
        surface.blit(battery, (6, 20))

    counter = assets.text(texts["notes_counter"].format(n=len(state.notes), total=len(content.notes)), size=10)
    surface.blit(counter, (WIDTH - counter.get_width() - 6, 6))
    y = 20
    for item in state.inventory:
        name = assets.text(content.items[item]["name"], (200, 200, 160), 10)
        surface.blit(name, (WIDTH - name.get_width() - 6, y))
        y += 12

    x = 6
    for hint in controls:
        label = assets.text(hint, (150, 150, 150), 10)
        surface.blit(label, (x, HEIGHT - 14))
        x += label.get_width() + 8
