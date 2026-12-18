"""One hero against another, standing within reach, until one falls.

A first test bench for stats, items and abilities before the map and the bots
exist. Time advances in fixed ticks; each tick both heroes act on the state at
its start and the results land together, so neither gets to act first. The
random draws (critical hits) come from one seeded generator: the same duel
with the same seed always ends the same way.

Each tick a hero who is not stunned:
- recovers energy_regen * dt;
- uses at most one ready ability it can pay for: heals and shields when
  below half health, everything else whenever ready, the ultimate first;
- makes a basic attack when its attack timer allows (attack speed, raised by
  haste), critical with crit_chance for CRIT_MULTIPLIER times the damage.

Damage goes through armor or magic resist, then through any shield. Lifesteal
and energy_steal return a share of the damage dealt.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .heroes import Ability, Hero
from .items import Inventory
from .stats import CRIT_MULTIPLIER, Stats, mitigation

TICK = 0.05
MAX_TIME = 180.0
EXECUTE_SHARE = 0.25          # execute abilities add this share of the target's missing health


@dataclass
class Fighter:
    hero: Hero
    stats: Stats
    level: int
    hp: float = 0.0
    energy: float = 0.0
    shield: float = 0.0
    shield_until: float = 0.0
    stunned_until: float = 0.0
    haste: float = 0.0
    haste_until: float = 0.0
    next_attack: float = 0.0
    ready_at: dict = field(default_factory=dict)
    dealt: float = 0.0
    healed: float = 0.0
    crits: int = 0
    attacks: int = 0
    casts: int = 0

    @classmethod
    def make(cls, hero: Hero, level: int = 0, items: list[str] | None = None) -> "Fighter":
        s = hero.stats(level, Inventory(items or [])).capped()
        if hero.passive.kind == "armor_aura":
            s = Stats(**{**s.__dict__, "armor": s.armor + hero.passive.value})
        return cls(hero, s, level, hp=s.max_hp, energy=s.max_energy)


@dataclass
class DuelResult:
    winner: str | None            # hero name, or None for a draw
    time: float
    hp_left: tuple[float, float]
    damage: tuple[float, float]
    crits: tuple[int, int]
    attacks: tuple[int, int]


def _hit(src: Fighter, dst: Fighter, raw: float, kind: str, now: float) -> float:
    """Apply raw damage of a kind (physical, magic or true) to dst; returns
    the damage that got through (shield included)."""
    if kind == "physical":
        dmg = raw * mitigation(dst.stats.armor)
    elif kind == "magic":
        dmg = raw * mitigation(dst.stats.resist)
    else:
        dmg = raw
    if src.hero.passive.kind == "first_strike" and dst.hp >= dst.stats.max_hp - 1e-9:
        dmg *= 1.0 + src.hero.passive.value
    if dst.shield > 0 and now < dst.shield_until:
        absorbed = min(dst.shield, dmg)
        dst.shield -= absorbed
        rest = dmg - absorbed
    else:
        rest = dmg
    dst.hp -= rest
    src.dealt += dmg
    s = src.stats
    if s.lifesteal:
        gain = min(dmg * s.lifesteal, s.max_hp - src.hp)
        src.hp += max(0.0, gain)
        src.healed += max(0.0, gain)
    if s.energy_steal:
        src.energy = min(s.max_energy, src.energy + dmg * s.energy_steal)
    return dmg


def _choose(f: Fighter, now: float) -> Ability | None:
    order = [f.hero.ultimate] if f.level >= 1 else []
    order += list(f.hero.abilities)
    for ab in order:
        if ab not in f.hero.usable(f.level):
            continue
        if now < f.ready_at.get(ab.name, 0.0) or f.energy < ab.energy:
            continue
        if ab.kind in ("heal", "shield") and f.hp > 0.5 * f.stats.max_hp:
            continue
        return ab
    return None


def _cast(f: Fighter, foe: Fighter, ab: Ability, now: float, events: list) -> None:
    f.energy -= ab.energy
    f.ready_at[ab.name] = now + ab.cooldown_with(f.stats)
    f.casts += 1
    amount = ab.amount(f.stats)
    kind = f.hero.damage
    if ab.kind in ("strike", "area", "dash"):
        events.append(("damage", f, foe, amount, kind))
    elif ab.kind == "stun":
        events.append(("damage", f, foe, amount, kind))
        events.append(("stun", f, foe, ab.duration, None))
    elif ab.kind == "execute":
        events.append(("execute", f, foe, amount, kind))
    elif ab.kind == "heal":
        gain = min(amount, f.stats.max_hp - f.hp)
        f.hp += gain
        f.healed += gain
    elif ab.kind == "shield":
        f.shield = amount
        f.shield_until = now + max(ab.duration, TICK)
    elif ab.kind == "haste":
        f.haste = ab.base
        f.haste_until = now + ab.duration


def duel(a: Hero, b: Hero, level_a: int = 0, level_b: int = 0, items_a=None, items_b=None,
         seed: int = 1, max_time: float = MAX_TIME) -> DuelResult:
    rng = random.Random(seed)
    fa, fb = Fighter.make(a, level_a, items_a), Fighter.make(b, level_b, items_b)
    now = 0.0
    while now < max_time:
        events: list = []
        for f, foe in ((fa, fb), (fb, fa)):
            f.energy = min(f.stats.max_energy, f.energy + f.stats.energy_regen * TICK)
            if now < f.stunned_until:
                continue
            ab = _choose(f, now)
            if ab is not None:
                _cast(f, foe, ab, now, events)
            if now >= f.next_attack:
                speed = f.stats.attack_speed * (1.0 + (f.haste if now < f.haste_until else 0.0))
                f.next_attack = now + 1.0 / speed
                crit = rng.random() < f.stats.crit_chance
                f.attacks += 1
                f.crits += crit
                events.append(("attack", f, foe, f.stats.attack * (CRIT_MULTIPLIER if crit else 1.0), "physical"))
        for kind, src, dst, value, dtype in events:
            if kind == "stun":
                dst.stunned_until = max(dst.stunned_until, now + value)
                continue
            if kind == "execute":
                value += EXECUTE_SHARE * (dst.stats.max_hp - dst.hp)
            dmg = _hit(src, dst, value, dtype, now)
            if kind == "attack" and dst.hero.passive.kind == "thorns":
                _hit(dst, src, dmg * dst.hero.passive.value, "true", now)
        now += TICK
        dead_a, dead_b = fa.hp <= 0, fb.hp <= 0
        if dead_a or dead_b:
            if dead_a and dead_b:
                winner = None
            else:
                winner = b.name if dead_a else a.name
            return _result(winner, now, fa, fb)
    return _result(None, now, fa, fb)


def _result(winner, now, fa, fb) -> DuelResult:
    return DuelResult(winner, round(now, 6), (max(0.0, fa.hp), max(0.0, fb.hp)), (fa.dealt, fb.dealt),
                      (fa.crits, fb.crits), (fa.attacks, fb.attacks))


def win_rate(a: Hero, b: Hero, n: int = 50, **kw) -> tuple[float, float, float]:
    """Share of n seeded duels won by a, by b, and drawn."""
    wins = {a.name: 0, b.name: 0, None: 0}
    for seed in range(1, n + 1):
        r = duel(a, b, seed=seed, **kw)
        wins[r.winner if r.winner in wins else None] += 1
    if a.name == b.name:
        return wins[a.name] / n, 0.0, wins[None] / n
    return wins[a.name] / n, wins[b.name] / n, wins[None] / n
