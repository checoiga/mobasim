# mobasim

A battle arena game played entirely by bots: two teams of heroes buy items,
hunt for each other's camps, fight over neutral objectives and race to
destroy the enemy base. The point is the simulation: run thousands of matches
and see which heroes, items and strategies win, and why.

Python 3.11+, standard library only. Every hero, item, name and number is
invented for this game.

## The game

**Heroes.** 20 heroes in four roles: tanks, supports, steady damage (DPS)
and burst damage, each dealing physical or magic damage. Every hero has two
abilities, an ultimate and a passive. Each role starts strong in the stats
that serve it: tanks in health and both defences, supports in energy,
healing and shields, DPS in attack speed and short cooldowns, burst heroes in
raw attack or magic power.

**Stats.** Attack, magic power, armor, magic resist, attack speed, critical
chance (a critical hit deals 1.25 times a normal one; up to 100 %), cooldown
reduction, lifesteal, maximum health, energy (spent on abilities), energy
regeneration per second and energy recovered on damage.

**Shop.** 12 basic items, one basic stat each. Any two different basic items
combine into a rare item and any two different rare items into a legendary
one: 66 rare and 2,145 legendary items. A combined item is more than the sum
of its parts (its stats are upgraded) and combining costs a fee.

**Gold.** Every hero earns the same gold per second. Kills pay more, with a
bonus for the heroes who helped. Neutral monsters appear on the map's
diagonal from time to time; the team that defeats one takes its gold.
Every enemy camp destroyed raises the team's gold per second.

**Map.** A square split along its diagonal, one triangle per team. Each team
has 5 camps at random places in its triangle, which the enemy has to find.
Heroes heal, shop and come back to life at any of their camps; the longer the
match, the longer the wait to come back. Camps defend themselves and can be
upgraded with gold to summon stronger minions and to resist longer.

**Levels.** A team starts at level 0 and goes up one level for every enemy
camp it destroys, up to 5, for the whole team. Levels raise the heroes' base
stats; ultimates unlock at level 1.

**Winning.** A team must destroy all 5 enemy camps before it can attack the
enemy base. Destroy the base and the match is won. Teams of 1 to 5 heroes.

## What is here (v0.1.0)

- **Stats and combat formulas** (`mobasim.stats`): damage through armor or
  magic resist, critical hits, the caps, effective health.
- **Shop** (`mobasim.items`): the 12 basic items, every rare and legendary
  combination, an inventory of six slots that uses owned components when
  buying a combined item.
- **Heroes** (`mobasim.heroes`): the 20 heroes, team-level growth, the
  ultimate unlocking at level 1, roster checks.
- **Duels** (`mobasim.duel`): two heroes standing within reach fight until
  one falls, in fixed ticks with a seeded random generator, so the same duel
  always ends the same way. A first test bench for stats, items and
  abilities, before the map and the bots exist.

```bash
pip install -e ".[dev]"
mobasim heroes
mobasim hero Kestrel --level 2 --items "iron_edge+keen_lens,leech_fang"
mobasim items --tier rare
mobasim combine iron_edge keen_lens
mobasim duel Kestrel Pembri --repeat 50
pytest -q
```

A first look: in one-against-one duels without items the tanks win most
(they are built to survive, and a duel has no team around them), the
supports least. Balance is measured in full team matches, not in duels.

## The hard problem

Making a whole match play itself, believably and fast enough to run
thousands of times:

1. **Match engine.** Every hero, minion, camp and neutral monster on the map
   in fixed time steps: movement and paths around the map, sight (camps
   must be found), basic attacks and abilities with areas, stuns, shields and
   healing, death and coming back after a growing wait, gold and levels.
   Deterministic: the same seed must replay the same match exactly.
2. **Bots.** Each hero decides every moment: search for enemy camps, push,
   defend, take a neutral objective, fight or retreat, heal, shop and plan
   item builds that suit its role, upgrade the team's camps. Teams must
   cooperate (focus the same target, protect the carry).
3. **Balance and studies.** Thousands of matches per configuration: win rate
   of every hero, role and item, match length, value of camp upgrades,
   whether any strategy dominates. Change the numbers and measure again.

## How success is checked

| Stage | Check |
|---|---|
| Stats, shop, heroes, duels (done) | Defence formula halves damage every 120 points; full critical chance crits every attack for exactly 1.25 times; every combined item beats the sum of its parts and costs more; owned components come off the price; six slots; roles start strong in their stats; duels repeat exactly with the same seed |
| Map | Camps always inside their own triangle and apart; neutral monsters on the diagonal; paths never leave the map; sight reveals a camp only within range |
| Match engine | Same seed, same match, bit for bit; gold earned equals gold spent plus gold held; nobody hits the base while an enemy camp stands; respawn waits grow with time |
| Bots | Every match ends with a destroyed base within a time limit; bots find hidden camps; a team of bots beats a team that only stands still |
| Balance | No hero above a stated win rate across thousands of matches; every role wins with some team; results stable between runs of the same size |
| Speed | Matches per minute measured for 1v1, 3v3 and 5v5 |

## Planned sessions

1. **Map and movement**: the square split by the diagonal, random camp
   placement, neutral spawns, paths, sight.
2. **Match engine**: heroes, minions and camps fighting in ticks, gold,
   levels, death and respawn, the win rule; replays.
3. **Bots**: decisions for each role, item builds, searching for camps,
   teamwork.
4. **Camps and economy**: camp upgrades, minion waves, gold for kills,
   assists and objectives, gold rate per destroyed camp.
5. **Balance studies**: thousands of matches, win rates by hero, role and
   item, tables and plots; tune and measure again.

## License

Apache-2.0
