"""Hero statistics and the combat formulas that use them.

Every number here is this project's own choice.

- attack: physical damage of a basic attack, and what physical abilities scale with;
- magic: magic power, what magic abilities scale with;
- armor / resist: defence against physical / magic damage. Damage taken is
  multiplied by DEFENSE_SCALE / (DEFENSE_SCALE + defence): 0 defence takes
  everything, every DEFENSE_SCALE points halve what is left after the first;
- attack_speed: basic attacks per second (capped);
- crit_chance: chance that a basic attack is critical, 0 to 1 (100 %); a
  critical hit deals CRIT_MULTIPLIER times a normal one;
- cooldown: cooldown reduction, the fraction taken off every ability's
  cooldown (capped);
- lifesteal: fraction of the damage dealt that heals the dealer;
- max_hp: maximum health;
- max_energy: abilities cost energy; with too little, an ability waits;
- energy_regen: energy recovered per second;
- energy_steal: fraction of the damage dealt recovered as energy;
- move_speed: map units per second;
- attack_range: reach of a basic attack, map units.
"""

from __future__ import annotations

from dataclasses import dataclass, fields, replace

CRIT_MULTIPLIER = 1.25
CRIT_CAP = 1.0
COOLDOWN_CAP = 0.5
ATTACK_SPEED_CAP = 3.0
LIFESTEAL_CAP = 0.5
DEFENSE_SCALE = 120.0

STAT_NAMES = ("attack", "magic", "armor", "resist", "attack_speed", "crit_chance", "cooldown",
              "lifesteal", "max_hp", "max_energy", "energy_regen", "energy_steal", "move_speed",
              "attack_range")

# how stats are written for people
LABELS = {
    "attack": "attack", "magic": "magic power", "armor": "armor", "resist": "magic resist",
    "attack_speed": "attack speed", "crit_chance": "critical chance", "cooldown": "cooldown reduction",
    "lifesteal": "lifesteal", "max_hp": "max health", "max_energy": "max energy",
    "energy_regen": "energy regen", "energy_steal": "energy on damage", "move_speed": "move speed",
    "attack_range": "attack range",
}
PERCENT = {"crit_chance", "cooldown", "lifesteal", "energy_steal"}


@dataclass(frozen=True)
class Stats:
    attack: float = 0.0
    magic: float = 0.0
    armor: float = 0.0
    resist: float = 0.0
    attack_speed: float = 0.0
    crit_chance: float = 0.0
    cooldown: float = 0.0
    lifesteal: float = 0.0
    max_hp: float = 0.0
    max_energy: float = 0.0
    energy_regen: float = 0.0
    energy_steal: float = 0.0
    move_speed: float = 0.0
    attack_range: float = 0.0

    def __add__(self, other: "Stats") -> "Stats":
        return Stats(**{n: getattr(self, n) + getattr(other, n) for n in STAT_NAMES})

    def scaled(self, k: float) -> "Stats":
        return Stats(**{n: getattr(self, n) * k for n in STAT_NAMES})

    def only(self, names) -> "Stats":
        return Stats(**{n: getattr(self, n) for n in names})

    def nonzero(self) -> dict[str, float]:
        return {n: getattr(self, n) for n in STAT_NAMES if getattr(self, n)}

    def capped(self) -> "Stats":
        """The values that actually apply in combat."""
        return replace(
            self,
            attack_speed=min(self.attack_speed, ATTACK_SPEED_CAP),
            crit_chance=min(max(self.crit_chance, 0.0), CRIT_CAP),
            cooldown=min(max(self.cooldown, 0.0), COOLDOWN_CAP),
            lifesteal=min(max(self.lifesteal, 0.0), LIFESTEAL_CAP),
        )

    def describe(self) -> str:
        parts = []
        for n, v in self.nonzero().items():
            parts.append(f"{LABELS[n]} {v:.0%}" if n in PERCENT else f"{LABELS[n]} {v:g}")
        return ", ".join(parts)

    @staticmethod
    def from_dict(data: dict) -> "Stats":
        unknown = set(data) - set(STAT_NAMES)
        if unknown:
            raise ValueError(f"unknown stats: {', '.join(sorted(unknown))}")
        return Stats(**{k: float(v) for k, v in data.items()})


def mitigation(defense: float) -> float:
    """Fraction of incoming damage that gets through a defence value."""
    return DEFENSE_SCALE / (DEFENSE_SCALE + max(0.0, defense))


def expected_attack_damage(attacker: Stats, target: Stats) -> float:
    """Average damage of one basic attack, counting critical hits."""
    a = attacker.capped()
    crit = 1.0 + a.crit_chance * (CRIT_MULTIPLIER - 1.0)
    return a.attack * crit * mitigation(target.armor)


def attack_dps(attacker: Stats, target: Stats) -> float:
    """Average basic-attack damage per second against a target."""
    return expected_attack_damage(attacker, target) * attacker.capped().attack_speed


def effective_hp(stats: Stats, physical_share: float = 0.5) -> float:
    """Damage needed to kill, for a given mix of physical and magic damage."""
    m = physical_share * mitigation(stats.armor) + (1 - physical_share) * mitigation(stats.resist)
    return stats.max_hp / m


def stat_names() -> tuple[str, ...]:
    return tuple(f.name for f in fields(Stats))
