"""Command line: ``mobasim heroes``, ``hero``, ``items``, ``combine`` and ``duel``."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from . import duel as duel_mod
from . import heroes, items
from .stats import PERCENT, STAT_NAMES, LABELS


def _items_arg(text: str | None) -> list[str]:
    return [t.strip() for t in text.split(",") if t.strip()] if text else []


def cmd_heroes(args) -> int:
    rows = [h for h in heroes.HEROES if not args.role or h.role == args.role]
    print(f"{'hero':<10} {'role':<8} {'damage':<9} {'abilities':<32} {'ultimate':<18} passive")
    for h in rows:
        abil = ", ".join(a.name for a in h.abilities)
        print(f"{h.name:<10} {h.role:<8} {h.damage:<9} {abil:<32} {h.ultimate.name:<18} {h.passive.name}")
    return 0


def cmd_hero(args) -> int:
    h = heroes.hero(args.name)
    inv = items.Inventory(_items_arg(args.items))
    s = h.stats(args.level, inv)
    print(f"{h.name}: {h.role}, {h.damage} damage, team level {args.level}")
    for n in STAT_NAMES:
        v = getattr(s, n)
        if v:
            print(f"  {LABELS[n]:<20} {v:.0%}" if n in PERCENT else f"  {LABELS[n]:<20} {v:g}")
    print("abilities:")
    for ab in h.abilities + (h.ultimate,):
        tag = " (ultimate)" if ab is h.ultimate else ""
        locked = "" if ab in h.usable(args.level) else f" - unlocks at team level {heroes.ULTIMATE_LEVEL}"
        print(f"  {ab.name}{tag}: {ab.kind}, {ab.amount(s):.0f}, energy {ab.energy:g}, "
              f"cooldown {ab.cooldown_with(s):.1f} s{locked}")
    print(f"passive: {h.passive.name} ({h.passive.kind} {h.passive.value:g})")
    return 0


def cmd_items(args) -> int:
    tiers = {"basic": items.basics(), "rare": items.rares()}
    if args.tier == "legendary":
        legs = [i for i in items.catalogue().values() if i.tier == "legendary"]
        print(f"{len(legs)} legendary items, every pair of different rare items; e.g.:")
        for it in legs[:10]:
            print(f"  {it.name}: {it.stats.describe()} - {it.cost} gold")
        return 0
    for it in tiers[args.tier]:
        print(f"{it.id:<28} {it.name:<16} {it.cost:>5} gold  {it.stats.describe()}")
    return 0


def cmd_combine(args) -> int:
    a, b = args.first, args.second
    if a in {i.id for i in items.basics()}:
        it = items.rare_of(a, b)
    else:
        it = items.legendary_of(a, b)
    parts = " + ".join(items.item(comp).name for comp in it.components)
    print(f"{parts} -> {it.name} ({it.tier})")
    print(f"  id: {it.id}")
    print(f"  stats: {it.stats.describe()}")
    print(f"  price: {it.cost} gold (components {sum(items.item(comp).cost for comp in it.components)} "
          f"+ {it.cost - sum(items.item(comp).cost for comp in it.components)} to combine)")
    return 0


def cmd_duel(args) -> int:
    a, b = heroes.hero(args.first), heroes.hero(args.second)
    kw = dict(level_a=args.level_a, level_b=args.level_b, items_a=_items_arg(args.items_a),
              items_b=_items_arg(args.items_b))
    if args.repeat > 1:
        wa, wb, dr = duel_mod.win_rate(a, b, n=args.repeat, **kw)
        print(f"{args.repeat} duels: {a.name} {wa:.0%}, {b.name} {wb:.0%}, draws {dr:.0%}")
        return 0
    r = duel_mod.duel(a, b, seed=args.seed, **kw)
    print(f"winner: {r.winner or 'draw'} after {r.time:.1f} s")
    for name, hp, dmg, c, n in zip((a.name, b.name), r.hp_left, r.damage, r.crits, r.attacks):
        print(f"  {name:<10} health left {hp:7.0f}  damage dealt {dmg:7.0f}  basic attacks {n} ({c} critical)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mobasim", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("heroes", help="list the 20 heroes")
    p.add_argument("--role", choices=heroes.ROLES)
    p.set_defaults(func=cmd_heroes)

    p = sub.add_parser("hero", help="one hero's stats at a team level, with items")
    p.add_argument("name")
    p.add_argument("--level", type=int, default=0)
    p.add_argument("--items", help="item ids, comma separated")
    p.set_defaults(func=cmd_hero)

    p = sub.add_parser("items", help="the shop")
    p.add_argument("--tier", choices=("basic", "rare", "legendary"), default="basic")
    p.set_defaults(func=cmd_items)

    p = sub.add_parser("combine", help="what two items make")
    p.add_argument("first")
    p.add_argument("second")
    p.set_defaults(func=cmd_combine)

    p = sub.add_parser("duel", help="two heroes fight until one falls")
    p.add_argument("first")
    p.add_argument("second")
    p.add_argument("--level-a", type=int, default=0)
    p.add_argument("--level-b", type=int, default=0)
    p.add_argument("--items-a")
    p.add_argument("--items-b")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--repeat", type=int, default=1, help="run this many seeded duels and give win rates")
    p.set_defaults(func=cmd_duel)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (KeyError, ValueError) as exc:
        print(f"error: {exc.args[0] if exc.args else exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
