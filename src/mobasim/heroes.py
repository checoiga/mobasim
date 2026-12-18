"""The 20 heroes: roles, base stats, two abilities, an ultimate and a passive.

Roles start strong in the stats that serve them:

- tank: health and both defences;
- support: energy, healing and shields; magic power;
- dps (steady damage): attack speed, a little critical chance, short cooldowns;
- burst: high attack or magic power, long-cooldown abilities that hit hard.

A hero deals physical or magic damage. The team level (0 to 5, one level for
every enemy camp destroyed) raises health, attack, magic, armor and resist by
LEVEL_GROWTH per level; the ultimate unlocks at level ULTIMATE_LEVEL.

Abilities are data: what they do (kind), how much (base plus a ratio of one
stat), what they cost (energy) and how often (cooldown). Every hero, name and
number is invented for this game.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from .items import Inventory
from .stats import Stats

LEVEL_GROWTH = 0.12
MAX_LEVEL = 5
ULTIMATE_LEVEL = 1
ROLES = ("tank", "support", "dps", "burst")
ABILITY_KINDS = ("strike", "area", "stun", "dash", "execute", "heal", "shield", "haste")
PASSIVE_KINDS = ("crit", "lifesteal", "energy_steal", "armor_aura", "heal_on_kill", "siege",
                 "thorns", "first_strike")


@dataclass(frozen=True)
class Ability:
    name: str
    kind: str                       # one of ABILITY_KINDS
    base: float                     # damage, heal, shield or bonus attack speed
    ratio: float = 0.0              # times ratio_stat, added to base
    ratio_stat: str = "attack"      # attack, magic or max_hp
    energy: float = 0.0
    cooldown: float = 8.0           # seconds, before cooldown reduction
    range: float = 6.0
    radius: float = 0.0             # area abilities
    duration: float = 0.0           # stun, shield or haste, seconds

    def amount(self, stats: Stats) -> float:
        return self.base + self.ratio * getattr(stats, self.ratio_stat)

    def cooldown_with(self, stats: Stats) -> float:
        return self.cooldown * (1.0 - stats.capped().cooldown)


@dataclass(frozen=True)
class Passive:
    name: str
    kind: str                       # one of PASSIVE_KINDS
    value: float


@dataclass(frozen=True)
class Hero:
    name: str
    role: str
    damage: str                     # physical or magic
    base: Stats
    abilities: tuple[Ability, Ability]
    ultimate: Ability
    passive: Passive

    def stats(self, level: int = 0, inventory: Inventory | None = None) -> Stats:
        """Stats at a team level with a set of items (passive included)."""
        if not 0 <= level <= MAX_LEVEL:
            raise ValueError(f"team level goes from 0 to {MAX_LEVEL}")
        grow = 1.0 + LEVEL_GROWTH * level
        growing = ("max_hp", "attack", "magic", "armor", "resist")
        s = replace(self.base, **{n: getattr(self.base, n) * grow for n in growing})
        if inventory is not None:
            s = s + inventory.stats()
        p = self.passive
        if p.kind == "crit":
            s = replace(s, crit_chance=s.crit_chance + p.value)
        elif p.kind == "lifesteal":
            s = replace(s, lifesteal=s.lifesteal + p.value)
        elif p.kind == "energy_steal":
            s = replace(s, energy_steal=s.energy_steal + p.value)
        return s

    def usable(self, level: int) -> tuple[Ability, ...]:
        return self.abilities + ((self.ultimate,) if level >= ULTIMATE_LEVEL else ())


# ---- role templates (team level 0) -------------------------------------------------

TEMPLATES = {
    "tank": Stats(attack=50, magic=10, armor=40, resist=35, attack_speed=0.70, max_hp=1100,
                  max_energy=300, energy_regen=4.0, move_speed=3.2, attack_range=1.5),
    "support": Stats(attack=40, magic=40, armor=25, resist=30, attack_speed=0.70, max_hp=760,
                     max_energy=420, energy_regen=6.0, move_speed=3.4, attack_range=5.0),
    "dps": Stats(attack=62, magic=10, armor=22, resist=22, attack_speed=1.00, crit_chance=0.05,
                 cooldown=0.10, max_hp=700, max_energy=260, energy_regen=4.0, move_speed=3.4,
                 attack_range=5.5),
    "burst": Stats(attack=58, magic=10, armor=20, resist=22, attack_speed=0.75, max_hp=680,
                   max_energy=360, energy_regen=5.0, move_speed=3.6, attack_range=4.0),
}
# magic damage dealers trade attack for magic power
MAGIC_SWAP = {"dps": (30, 60), "burst": (32, 70), "support": (35, 50)}


def _base(role: str, damage: str, **tweak) -> Stats:
    s = TEMPLATES[role]
    if damage == "magic" and role in MAGIC_SWAP:
        attack, magic = MAGIC_SWAP[role]
        s = replace(s, attack=attack, magic=magic)
    if damage == "physical" and role == "burst":
        s = replace(s, attack=72, attack_range=1.5)
    return replace(s, **tweak)


def _hero(name, role, damage, tweak, a1, a2, ult, passive) -> Hero:
    return Hero(name, role, damage, _base(role, damage, **tweak), (Ability(*a1[:2], **a1[2]),
                Ability(*a2[:2], **a2[2])), Ability(*ult[:2], **ult[2]), Passive(*passive))


P, M = "physical", "magic"
A, MG, HP = "attack", "magic", "max_hp"

HEROES: tuple[Hero, ...] = (
    # ---- tanks ----------------------------------------------------------------------
    _hero("Brontar", "tank", P, {},
          ("Shoulder Rush", "dash", dict(base=60, ratio=0.04, ratio_stat=HP, energy=50, cooldown=10, range=7)),
          ("Stone Skin", "shield", dict(base=150, ratio=0.10, ratio_stat=HP, energy=60, cooldown=14, duration=4)),
          ("Quake", "stun", dict(base=120, ratio=0.06, ratio_stat=HP, energy=100, cooldown=40, radius=4,
                                 duration=1.5, range=4)),
          ("Granite Hide", "thorns", 0.15)),
    _hero("Ossiva", "tank", M, {"resist": 45},
          ("Bone Ward", "shield", dict(base=120, ratio=0.12, ratio_stat=HP, energy=60, cooldown=12, duration=4)),
          ("Marrow Pulse", "area", dict(base=70, ratio=0.30, ratio_stat=MG, energy=50, cooldown=8, radius=3,
                                        range=3)),
          ("Ossuary Bind", "stun", dict(base=100, ratio=0.5, ratio_stat=MG, energy=100, cooldown=45, duration=2.0,
                                        range=6)),
          ("Calcified", "armor_aura", 10)),
    _hero("Kelvane", "tank", P, {"armor": 50},
          ("Shield Bash", "stun", dict(base=50, ratio=0.5, ratio_stat=A, energy=50, cooldown=11, duration=0.8,
                                       range=2)),
          ("Rally", "haste", dict(base=0.30, energy=40, cooldown=15, duration=4)),
          ("Bulwark", "shield", dict(base=300, ratio=0.15, ratio_stat=HP, energy=100, cooldown=50, duration=6)),
          ("Front Line", "armor_aura", 12)),
    _hero("Mudrock", "tank", P, {"max_hp": 1250},
          ("Mud Slam", "area", dict(base=60, ratio=0.04, ratio_stat=HP, energy=50, cooldown=9, radius=3, range=3)),
          ("Sink", "stun", dict(base=30, ratio=0.3, ratio_stat=A, energy=60, cooldown=14, duration=1.0, range=5)),
          ("Landslide", "area", dict(base=150, ratio=0.08, ratio_stat=HP, energy=100, cooldown=45, radius=5,
                                     range=6)),
          ("Heavy", "heal_on_kill", 150)),
    # ---- supports -------------------------------------------------------------------
    _hero("Pembri", "support", M, {},
          ("Mending Light", "heal", dict(base=90, ratio=0.5, ratio_stat=MG, energy=70, cooldown=8, range=7)),
          ("Glimmer Bolt", "strike", dict(base=60, ratio=0.5, ratio_stat=MG, energy=40, cooldown=6, range=7)),
          ("Sanctuary", "heal", dict(base=250, ratio=1.0, ratio_stat=MG, energy=150, cooldown=60, range=9,
                                     radius=6)),
          ("Kindness", "energy_steal", 0.05)),
    _hero("Talwyn", "support", M, {},
          ("Ward Light", "shield", dict(base=110, ratio=0.6, ratio_stat=MG, energy=70, cooldown=9, duration=3, range=7)),
          ("Snare Vine", "stun", dict(base=40, ratio=0.4, ratio_stat=MG, energy=60, cooldown=12, duration=1.2,
                                      range=7)),
          ("Warding Dome", "shield", dict(base=220, ratio=1.0, ratio_stat=MG, energy=150, cooldown=55, duration=4,
                                          radius=6, range=6)),
          ("Steady Hands", "armor_aura", 8)),
    _hero("Ysolde", "support", P, {"attack": 48},
          ("War Song", "haste", dict(base=0.35, energy=60, cooldown=14, duration=4, radius=6)),
          ("Lance Throw", "strike", dict(base=50, ratio=0.8, ratio_stat=A, energy=40, cooldown=7, range=8)),
          ("Last Stand", "heal", dict(base=200, ratio=1.2, ratio_stat=A, energy=140, cooldown=55, range=8,
                                      radius=6)),
          ("Inspiring", "first_strike", 0.15)),
    _hero("Marenne", "support", M, {"max_energy": 500},
          ("Tide Pool", "heal", dict(base=70, ratio=0.4, ratio_stat=MG, energy=60, cooldown=6, range=7)),
          ("Undertow", "stun", dict(base=50, ratio=0.5, ratio_stat=MG, energy=70, cooldown=13, duration=1.0,
                                    range=7)),
          ("Riptide", "area", dict(base=150, ratio=0.8, ratio_stat=MG, energy=140, cooldown=50, radius=5,
                                   range=8)),
          ("Flowing", "energy_steal", 0.06)),
    # ---- steady damage, physical ----------------------------------------------------------
    _hero("Ravik", "dps", P, {},
          ("Twin Shot", "strike", dict(base=40, ratio=0.7, ratio_stat=A, energy=30, cooldown=5, range=6)),
          ("Fervor", "haste", dict(base=0.40, energy=40, cooldown=12, duration=4)),
          ("Lead Rain", "area", dict(base=120, ratio=1.4, ratio_stat=A, energy=100, cooldown=40, radius=4,
                                        range=7)),
          ("Sharp Eye", "crit", 0.15)),
    _hero("Solenne", "dps", P, {"attack_range": 6.5},
          ("Long Arrow", "strike", dict(base=50, ratio=0.8, ratio_stat=A, energy=40, cooldown=6, range=8)),
          ("Pin Down", "stun", dict(base=30, ratio=0.4, ratio_stat=A, energy=50, cooldown=14, duration=0.8,
                                    range=7)),
          ("Sunfall Volley", "area", dict(base=100, ratio=1.2, ratio_stat=A, energy=100, cooldown=45, radius=5,
                                          range=9)),
          ("Steady Aim", "crit", 0.10)),
    _hero("Dorvan", "dps", P, {"attack_range": 1.5, "max_hp": 820, "armor": 30},
          ("Cleave", "area", dict(base=40, ratio=0.7, ratio_stat=A, energy=40, cooldown=6, radius=2.5, range=2)),
          ("Battle Trance", "haste", dict(base=0.50, energy=50, cooldown=14, duration=3)),
          ("Rampage", "execute", dict(base=100, ratio=1.0, ratio_stat=A, energy=100, cooldown=40, range=3)),
          ("Red Hunger", "lifesteal", 0.10)),
    # ---- steady damage, magic -------------------------------------------------------------
    _hero("Embrisa", "dps", M, {},
          ("Cinder", "strike", dict(base=50, ratio=0.6, ratio_stat=MG, energy=30, cooldown=4, range=7)),
          ("Kindle", "area", dict(base=40, ratio=0.5, ratio_stat=MG, energy=50, cooldown=7, radius=3, range=7)),
          ("Wildfire", "area", dict(base=150, ratio=1.0, ratio_stat=MG, energy=120, cooldown=45, radius=5,
                                    range=8)),
          ("Smoulder", "energy_steal", 0.06)),
    _hero("Noctavel", "dps", M, {"cooldown": 0.15},
          ("Night Needle", "strike", dict(base=45, ratio=0.55, ratio_stat=MG, energy=30, cooldown=3.5, range=7)),
          ("Dim", "stun", dict(base=40, ratio=0.4, ratio_stat=MG, energy=60, cooldown=13, duration=1.0, range=7)),
          ("Umbra", "area", dict(base=140, ratio=1.0, ratio_stat=MG, energy=120, cooldown=45, radius=5, range=8)),
          ("Moonlit", "first_strike", 0.10)),
    _hero("Hollin", "dps", M, {"max_hp": 760},
          ("Hollow Beam", "strike", dict(base=55, ratio=0.6, ratio_stat=MG, energy=35, cooldown=5, range=7)),
          ("Echo Ward", "shield", dict(base=100, ratio=0.5, ratio_stat=MG, energy=60, cooldown=14, duration=3)),
          ("Resonance", "area", dict(base=130, ratio=0.9, ratio_stat=MG, energy=110, cooldown=40, radius=4,
                                     range=7)),
          ("Siege Song", "siege", 0.25)),
    # ---- burst, physical ------------------------------------------------------------------
    _hero("Kestrel", "burst", P, {},
          ("Dive", "dash", dict(base=60, ratio=0.9, ratio_stat=A, energy=50, cooldown=9, range=7)),
          ("Claw Rake", "strike", dict(base=70, ratio=1.0, ratio_stat=A, energy=50, cooldown=8, range=2)),
          ("Plunge", "execute", dict(base=150, ratio=1.6, ratio_stat=A, energy=100, cooldown=50,
                                               range=8)),
          ("Ambush", "first_strike", 0.20)),
    _hero("Jarrow", "burst", P, {"max_hp": 760},
          ("Hook", "stun", dict(base=60, ratio=0.7, ratio_stat=A, energy=60, cooldown=12, duration=0.8, range=6)),
          ("Gut", "strike", dict(base=80, ratio=1.1, ratio_stat=A, energy=50, cooldown=9, range=2)),
          ("Butcher", "execute", dict(base=120, ratio=1.4, ratio_stat=A, energy=100, cooldown=45, range=3)),
          ("Gorge", "heal_on_kill", 200)),
    _hero("Fennick", "burst", P, {"attack_range": 5.0},
          ("Trick Shot", "strike", dict(base=60, ratio=1.0, ratio_stat=A, energy=40, cooldown=7, range=7)),
          ("Smoke Step", "dash", dict(base=30, ratio=0.5, ratio_stat=A, energy=50, cooldown=12, range=6)),
          ("Wisp Fire", "area", dict(base=130, ratio=1.5, ratio_stat=A, energy=100, cooldown=45, radius=3,
                                    range=7)),
          ("Cunning", "crit", 0.12)),
    # ---- burst, magic ---------------------------------------------------------------------
    _hero("Pyrelle", "burst", M, {},
          ("Flare", "strike", dict(base=80, ratio=0.8, ratio_stat=MG, energy=60, cooldown=8, range=7)),
          ("Scorch", "area", dict(base=70, ratio=0.7, ratio_stat=MG, energy=70, cooldown=10, radius=3, range=7)),
          ("Pyre", "execute", dict(base=200, ratio=1.4, ratio_stat=MG, energy=140, cooldown=55, range=8)),
          ("Kindling", "first_strike", 0.15)),
    _hero("Zandrel", "burst", M, {"max_energy": 420},
          ("Arc Bolt", "strike", dict(base=75, ratio=0.75, ratio_stat=MG, energy=55, cooldown=7, range=7)),
          ("Static Hold", "stun", dict(base=50, ratio=0.5, ratio_stat=MG, energy=70, cooldown=13, duration=1.2,
                                       range=7)),
          ("Thunderhead", "area", dict(base=180, ratio=1.2, ratio_stat=MG, energy=140, cooldown=50, radius=5,
                                       range=8)),
          ("Overcharge", "energy_steal", 0.08)),
    _hero("Calyx", "burst", M, {"max_hp": 720},
          ("Thorn Burst", "area", dict(base=70, ratio=0.7, ratio_stat=MG, energy=60, cooldown=9, radius=3, range=6)),
          ("Bloom", "shield", dict(base=100, ratio=0.6, ratio_stat=MG, energy=60, cooldown=14, duration=3)),
          ("Wilting", "execute", dict(base=180, ratio=1.3, ratio_stat=MG, energy=130, cooldown=50, range=7)),
          ("Petal Drain", "lifesteal", 0.08)),
)

BY_NAME = {h.name.lower(): h for h in HEROES}


def hero(name: str) -> Hero:
    try:
        return BY_NAME[name.lower()]
    except KeyError:
        raise KeyError(f"no hero {name!r}; heroes: {', '.join(h.name for h in HEROES)}") from None


def problems() -> list[str]:
    """Checks on the roster."""
    out = []
    if len(HEROES) != 20:
        out.append(f"expected 20 heroes, found {len(HEROES)}")
    if len(BY_NAME) != len(HEROES):
        out.append("hero names must be unique")
    for h in HEROES:
        if h.role not in ROLES:
            out.append(f"{h.name}: unknown role {h.role}")
        if h.damage not in ("physical", "magic"):
            out.append(f"{h.name}: damage must be physical or magic")
        if h.passive.kind not in PASSIVE_KINDS:
            out.append(f"{h.name}: unknown passive {h.passive.kind}")
        for ab in h.abilities + (h.ultimate,):
            if ab.kind not in ABILITY_KINDS:
                out.append(f"{h.name}: unknown ability kind {ab.kind}")
            if ab.energy > h.base.max_energy:
                out.append(f"{h.name}: {ab.name} costs more energy than the hero has")
        if h.ultimate.cooldown <= max(a.cooldown for a in h.abilities):
            out.append(f"{h.name}: the ultimate must have the longest cooldown")
    return out
