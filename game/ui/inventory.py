from collections import Counter

import pygame

from ..engine import assets
from ..engine.state import GameState
from ..world.loader import Content

PANEL = pygame.Rect(6, 48, 350, 212)
ITEM_ICONS = {
    "battery": "item_battery",
    "flashlight": "item_flashlight",
    "key_cellar": "klucz_piwnica",
    "fuse_a": "item_fuse_a",
    "fuse_b": "item_fuse_b",
    "fuse_c": "item_fuse_c",
}
ITEM_ROW_HEIGHT = 22
ITEM_ICON_SIZE = (20, 20)
ITEM_ICON_SIZES = {"key_cellar": (20, 12)}


class InventoryPanel:
    def __init__(self, content: Content):
        self.content = content
        self.open = False

    def close(self) -> None:
        self.open = False

    def items(self, state: GameState) -> list[tuple[str, int]]:
        counts = Counter(state.inventory)
        battery_count = state.counters.get("batteries_collected", 0)
        if battery_count:
            counts["battery"] = battery_count
        return [
            (item_id, count)
            for item_id, count in counts.items()
            if count > 0 and item_id in self.content.items and item_id not in self.content.notes
        ]

    def draw(self, surface: pygame.Surface, state: GameState) -> None:
        if not self.open:
            return

        pygame.draw.rect(surface, (18, 15, 13), PANEL)
        pygame.draw.rect(surface, (126, 105, 78), PANEL, 2)
        title = assets.text("Ekwipunek", (230, 215, 185), 11)
        surface.blit(title, (PANEL.x + 9, PANEL.y + 7))
        close_hint = assets.text("[I] Zamknij", (155, 155, 155), 8)
        surface.blit(close_hint, (PANEL.right - close_hint.get_width() - 9, PANEL.y + 9))

        bag_size = (120, 120)
        surface.blit(assets.image("plecak_ekwipunek", bag_size), (PANEL.x + 8, PANEL.y + 42))

        entries = self.items(state)
        if not entries:
            empty = assets.text("Pusto.", (190, 185, 170), 9)
            surface.blit(empty, (PANEL.x + 150, PANEL.y + 42))
            return

        for index, (item_id, count) in enumerate(entries):
            item = self.content.items[item_id]
            icon_name = ITEM_ICONS.get(item_id, f"item_{item_id}")
            icon_label = "K" if item_id.startswith("key_") else item_id[:2].upper()
            icon_size = ITEM_ICON_SIZES.get(item_id, ITEM_ICON_SIZE)
            icon = assets.image(icon_name, icon_size, (105, 91, 66), icon_label)
            x = PANEL.x + 145
            y = PANEL.y + 36 + index * ITEM_ROW_HEIGHT
            surface.blit(icon, (x, y + (ITEM_ICON_SIZE[1] - icon_size[1]) // 2))
            quantity = f" ×{count}" if count > 1 else ""
            label = assets.text(f"{item['name']}{quantity}", (210, 205, 190), 8)
            surface.blit(label, (x + ITEM_ICON_SIZE[0] + 5, y + 5))