"""The shop: basic, rare and legendary items.

- Basic items give one basic stat each.
- Any two different basic items combine into a rare item.
- Any two different rare items combine into a legendary item.

A combined item is better than its parts: its stats are the sum of its
components times an upgrade factor (RARE_UPGRADE, LEGENDARY_UPGRADE), and
combining costs a fee on top of the components. Owning a component makes the
combined item cheaper by that component's price; buying it uses the
component up. Names are made from the parts' names, so 66 rare and 2,145
legendary items need no hand-written list.

Every name, price and value is invented for this game.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations

from .stats import Stats

RARE_UPGRADE = 1.25
LEGENDARY_UPGRADE = 1.30
RARE_FEE = 150
LEGENDARY_FEE = 400
INVENTORY_SLOTS = 6


@dataclass(frozen=True)
class Item:
    id: str
    name: str
    tier: str                     # basic, rare or legendary
    stats: Stats
    cost: int                     # full price, components included
    components: tuple[str, ...] = ()


# id, adjective, noun, price, stat, value
_BASICS = (
    ("iron_edge", "Iron", "Edge", 300, "attack", 12),
    ("ember_tome", "Ember", "Tome", 300, "magic", 20),
    ("plated_vest", "Plated", "Vest", 300, "armor", 15),
    ("warded_cloak", "Warded", "Cloak", 300, "resist", 15),
    ("quick_gloves", "Quick", "Gloves", 300, "attack_speed", 0.15),
    ("keen_lens", "Keen", "Lens", 350, "crit_chance", 0.10),
    ("sand_charm", "Sand", "Charm", 350, "cooldown", 0.08),
    ("leech_fang", "Leech", "Fang", 350, "lifesteal", 0.06),
    ("heart_stone", "Heart", "Stone", 300, "max_hp", 150),
    ("spark_vial", "Spark", "Vial", 250, "max_energy", 100),
    ("dew_pendant", "Dew", "Pendant", 250, "energy_regen", 1.5),
    ("siphon_ring", "Siphon", "Ring", 300, "energy_steal", 0.04),
)
_WORDS = {b[0]: (b[1], b[2]) for b in _BASICS}


def _basic(entry) -> Item:
    iid, adj, noun, price, stat, value = entry
    return Item(iid, f"{adj} {noun}", "basic", Stats(**{stat: value}), price)


@lru_cache(maxsize=1)
def basics() -> tuple[Item, ...]:
    return tuple(_basic(b) for b in _BASICS)


def _rare(a: Item, b: Item) -> Item:
    adj, _ = _WORDS[a.id]
    _, noun = _WORDS[b.id]
    return Item(f"{a.id}+{b.id}", f"{adj} {noun}", "rare", (a.stats + b.stats).scaled(RARE_UPGRADE),
                a.cost + b.cost + RARE_FEE, (a.id, b.id))


@lru_cache(maxsize=1)
def rares() -> tuple[Item, ...]:
    return tuple(_rare(a, b) for a, b in combinations(basics(), 2))


def _legendary(a: Item, b: Item) -> Item:
    return Item(f"{a.id}|{b.id}", f"Grand {a.name} of the {b.name}", "legendary",
                (a.stats + b.stats).scaled(LEGENDARY_UPGRADE), a.cost + b.cost + LEGENDARY_FEE, (a.id, b.id))


@lru_cache(maxsize=1)
def catalogue() -> dict[str, Item]:
    """Every item by id (basic, rare and legendary)."""
    out = {i.id: i for i in basics()}
    out.update({i.id: i for i in rares()})
    for a, b in combinations(rares(), 2):
        leg = _legendary(a, b)
        out[leg.id] = leg
    return out


def item(item_id: str) -> Item:
    try:
        return catalogue()[item_id]
    except KeyError:
        raise KeyError(f"no item {item_id!r}") from None


def rare_of(a: str, b: str) -> Item:
    """The rare item two basic items make, in either order."""
    order = [x.id for x in basics()]
    if a == b or a not in order or b not in order:
        raise ValueError("a rare item needs two different basic items")
    first, second = sorted((a, b), key=order.index)
    return item(f"{first}+{second}")


def legendary_of(a: str, b: str) -> Item:
    """The legendary item two rare items make, in either order."""
    order = [x.id for x in rares()]
    if a == b or a not in order or b not in order:
        raise ValueError("a legendary item needs two different rare items")
    first, second = sorted((a, b), key=order.index)
    return item(f"{first}|{second}")


class Inventory:
    """Six slots. Buying a combined item uses up the components already owned
    (they come off the price); the rest is paid in gold."""

    def __init__(self, items: list[str] | None = None):
        self.items: list[str] = list(items or [])
        if len(self.items) > INVENTORY_SLOTS:
            raise ValueError("an inventory holds at most six items")

    def price(self, item_id: str) -> tuple[int, list[str]]:
        """Gold still to pay for an item, and the owned items it would use."""
        owned = list(self.items)
        used: list[str] = []

        def cost(iid: str) -> int:
            if iid in owned:
                owned.remove(iid)
                used.append(iid)
                return 0
            it = item(iid)
            if not it.components:
                return it.cost
            fee = it.cost - sum(item(comp).cost for comp in it.components)
            return fee + sum(cost(comp) for comp in it.components)

        return cost(item_id), used

    def can_buy(self, item_id: str, gold: float) -> bool:
        price, used = self.price(item_id)
        return price <= gold and len(self.items) - len(used) + 1 <= INVENTORY_SLOTS

    def buy(self, item_id: str, gold: float) -> float:
        """Buy an item; returns the gold left. Raises if it cannot."""
        price, used = self.price(item_id)
        if price > gold:
            raise ValueError(f"{item(item_id).name} costs {price}, only {gold:.0f} gold")
        if len(self.items) - len(used) + 1 > INVENTORY_SLOTS:
            raise ValueError("no free slot")
        for u in used:
            self.items.remove(u)
        self.items.append(item_id)
        return gold - price

    def stats(self) -> Stats:
        total = Stats()
        for iid in self.items:
            total = total + item(iid).stats
        return total

    def value(self) -> int:
        return sum(item(i).cost for i in self.items)
