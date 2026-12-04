import pygame

from ..engine import assets
from ..engine.config import HEIGHT, WIDTH


class CodePuzzle:
    def __init__(self, puzzle_id: str, data: dict):
        self.id = puzzle_id
        self.title = data["title"]
        self.code = str(data["code"])
        self.digits = data["digits"]
        self.success = data["success"]
        self.failure = data["failure"]
        self.controls = data["controls"]
        self.incomplete = data["incomplete"]
        if not self.code.isdigit() or len(self.code) != self.digits:
            raise ValueError(f"zagadka '{puzzle_id}': kod musi mieć {self.digits} cyfr")
        self.entered = ""
        self.feedback = ""
        self.solved = False

    def update(self, inp, state=None) -> None:
        for digit in range(10):
            if inp.pressed(f"puzzle_digit_{digit}"):
                if len(self.entered) < self.digits:
                    self.entered += str(digit)
                    self.feedback = ""
                break

        if inp.pressed("puzzle_backspace"):
            self.entered = self.entered[:-1]
            self.feedback = ""

        if inp.pressed("interact") or inp.pressed("puzzle_confirm"):
            if len(self.entered) == self.digits:
                if self.entered == self.code:
                    self.solved = True
                else:
                    self.entered = ""
                    self.feedback = self.failure
            else:
                self.feedback = self.incomplete.format(digits=self.digits)

    def draw(self, surface: pygame.Surface) -> None:
        panel = pygame.Rect(20, HEIGHT - 112, WIDTH - 40, 108)
        pygame.draw.rect(surface, (12, 12, 16), panel)
        pygame.draw.rect(surface, (130, 120, 104), panel, 1)

        title = assets.text(self.title, size=12, color=(240, 230, 205))
        surface.blit(title, (panel.x + 12, panel.y + 8))

        slots = "  ".join(self.entered[i] if i < len(self.entered) else "_" for i in range(self.digits))
        code = assets.text(slots, size=16, color=(255, 255, 255))
        surface.blit(code, (panel.x + 12, panel.y + 28))

        controls = assets.text(self.controls, size=8)
        surface.blit(controls, (panel.x + 12, panel.y + 60))
        if self.feedback:
            feedback = assets.text(self.feedback, (220, 150, 140), 9)
            surface.blit(feedback, (panel.x + 12, panel.y + 79))


class OrderedFusePuzzle:
    interact_on_solved = False

    def __init__(self, puzzle_id: str, data: dict, state):
        self.id = puzzle_id
        self.title = data["title"]
        self.order = data["order"]
        self.choices = data["choices"]
        self.scheme = data["scheme"]
        self.success = data["success"]
        self.failure = data["failure"]
        self.missing = data["missing"]
        self.controls = data["controls"]
        self.completion_flag = data["completion_flag"]
        items = [choice["item"] for choice in self.choices]
        if len(self.order) != 3 or len(set(self.order)) != 3 or set(items) != set(self.order):
            raise ValueError(f"zagadka '{puzzle_id}': kolejność musi zawierać trzy różne bezpieczniki")
        self.progress = self._progress_from_flags(state.flags)
        self.feedback = ""
        self.solved = self.progress == len(self.order)

    def _progress_from_flags(self, flags: set[str]) -> int:
        progress = 0
        while progress < len(self.order) and f"fuse_installed:{self.order[progress]}" in flags:
            progress += 1
        return progress

    def update(self, inp, state) -> None:
        for index, choice in enumerate(self.choices, start=1):
            if not inp.pressed(f"puzzle_digit_{index}"):
                continue

            item = choice["item"]
            if item not in state.inventory:
                self.feedback = self.missing.format(name=choice["label"])
            elif self.progress >= len(self.order) or item != self.order[self.progress]:
                self.feedback = self.failure
            else:
                state.inventory.remove(item)
                state.flags.add(f"fuse_installed:{item}")
                self.progress += 1
                self.feedback = ""
                self.solved = self.progress == len(self.order)
            break

    def draw(self, surface: pygame.Surface) -> None:
        panel = pygame.Rect(16, HEIGHT - 124, WIDTH - 32, 120)
        pygame.draw.rect(surface, (12, 12, 16), panel)
        pygame.draw.rect(surface, (130, 120, 104), panel, 1)

        title = assets.text(self.title, size=12, color=(240, 230, 205))
        surface.blit(title, (panel.x + 12, panel.y + 7))
        scheme = assets.text(self.scheme, size=10, color=(220, 210, 185))
        surface.blit(scheme, (panel.x + 12, panel.y + 25))
        progress = assets.text(f"Włożono: {self.progress}/{len(self.order)}", size=10)
        surface.blit(progress, (panel.x + 12, panel.y + 43))

        choices = "   ".join(f"{i}: {choice['label']}" for i, choice in enumerate(self.choices, start=1))
        options = assets.text(choices, size=9)
        surface.blit(options, (panel.x + 12, panel.y + 60))
        controls = assets.text(self.controls, size=8)
        surface.blit(controls, (panel.x + 12, panel.y + 77))
        if self.feedback:
            feedback = assets.text(self.feedback, (220, 150, 140), 9)
            surface.blit(feedback, (panel.x + 12, panel.y + 96))


def create_puzzle(puzzle_id: str, data: dict, state):
    if data.get("type") == "ordered_fuses":
        return OrderedFusePuzzle(puzzle_id, data, state)
    return CodePuzzle(puzzle_id, data)