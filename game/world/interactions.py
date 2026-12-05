"""Logika interakcji z obiektami. Zwraca wynik, a scena decyduje, co pokazać."""
from dataclasses import dataclass, field

from ..engine.events import EventBus
from ..mechanics.flashlight import BATTERY_RECHARGE_AMOUNT, recharge_battery
from ..engine.state import GameState
from .interactables import Interactable
from .loader import Content


@dataclass
class Outcome:
    messages: list[str] = field(default_factory=list)
    read_note: str | None = None
    toggle_hide: bool = False


def add_item(state: GameState, bus: EventBus, item: str) -> None:
    state.inventory.append(item)
    bus.emit("item_picked", id=item)


def has_item(state: GameState, item: str) -> bool:
    return item in state.inventory


def interact(obj: Interactable, state: GameState, bus: EventBus, content: Content) -> Outcome:
    texts, items, flags = content.texts, content.items, state.flags

    def collect(item_id: str) -> str:
        if item_id == "battery":
            bus.emit("item_picked", id=item_id)
            state.counters["batteries_collected"] = state.counters.get("batteries_collected", 0) + 1
            recharge_battery(state, BATTERY_RECHARGE_AMOUNT)
            return texts["battery_status"].format(battery=round(state.battery))
        add_item(state, bus, item_id)
        return texts["container_found"].format(name=items[item_id]["name"])

    if obj.type == "pickup":
        flags.add(f"taken:{obj.id}")
        if obj.item == "battery":
            message = collect(obj.item)
            return Outcome([texts["picked"].format(name=items[obj.item]["name"]), message])
        add_item(state, bus, obj.item)
        return Outcome([texts["picked"].format(name=items[obj.item]["name"])])

    if obj.type == "note":
        flags.add(f"taken:{obj.id}")
        state.notes.add(obj.note)
        bus.emit("note_picked", id=obj.note)
        return Outcome(read_note=obj.note)

    if obj.type == "container" and obj.shows_items:
        if f"opened:{obj.id}" not in flags:  # pierwsze E: tylko otwiera, przedmioty widać w środku
            flags.add(f"opened:{obj.id}")
            bus.emit("container_opened", id=obj.id)
            messages = [obj.text] if obj.text else []
            if not obj.all_items():
                messages.append(texts["container_empty"])
            return Outcome(messages)
        remaining = obj.remaining_items(flags)
        if not remaining:
            return Outcome([texts["container_done"]])
        flags.add(f"took:{obj.id}:{remaining[0]}")  # kolejne E: zabiera następny przedmiot
        return Outcome([collect(remaining[0])])

    if obj.type == "container":
        if f"opened:{obj.id}" in flags:
            return Outcome([texts["container_done"]])
        flags.add(f"opened:{obj.id}")
        bus.emit("container_opened", id=obj.id)
        messages = [obj.text] if obj.text else []
        item_ids = ([obj.item] if obj.item else []) + obj.extra_items
        if item_ids:
            messages.extend(collect(item_id) for item_id in item_ids)
        else:
            messages.append(texts["container_empty"])
        return Outcome(messages)

    if obj.type == "radio":
        n = state.counters.get(obj.id, 0)
        state.counters[obj.id] = n + 1
        flags.add(f"on:{obj.id}")  # po pierwszym włączeniu radio świeci
        bus.emit("radio_played", id=obj.id)
        return Outcome([obj.lines[n % len(obj.lines)]] if obj.lines else [])

    if obj.type == "hide":
        return Outcome(toggle_hide=True)

    bus.emit("examined", id=obj.id)
    return Outcome([obj.text] if obj.text else [])
