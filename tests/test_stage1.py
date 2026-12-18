import itertools

import pytest

from mobasim import duel as D
from mobasim import heroes as H
from mobasim import items as I
from mobasim.cli import main
from mobasim.stats import (CRIT_MULTIPLIER, DEFENSE_SCALE, Stats, attack_dps, effective_hp,
                           expected_attack_damage, mitigation)


# ---- stats and formulas ----------------------------------------------------------------

def test_defence_halves_damage_every_scale_points():
    assert mitigation(0) == 1.0
    assert mitigation(DEFENSE_SCALE) == pytest.approx(0.5)
    assert mitigation(3 * DEFENSE_SCALE) == pytest.approx(0.25)
    assert mitigation(-50) == 1.0
    assert all(mitigation(d) > mitigation(d + 10) for d in range(0, 300, 10))


def test_critical_hits_and_the_caps():
    target = Stats(armor=0)
    plain = Stats(attack=100, attack_speed=1.0)
    assert expected_attack_damage(plain, target) == pytest.approx(100)
    full = Stats(attack=100, attack_speed=1.0, crit_chance=1.0)
    assert expected_attack_damage(full, target) == pytest.approx(100 * CRIT_MULTIPLIER)
    over = Stats(attack=100, attack_speed=1.0, crit_chance=1.7)          # capped at 100 %
    assert expected_attack_damage(over, target) == pytest.approx(100 * CRIT_MULTIPLIER)
    assert Stats(cooldown=0.9).capped().cooldown == 0.5
    assert attack_dps(Stats(attack=50, attack_speed=9), target) == pytest.approx(150)    # 3 attacks/s cap


def test_effective_health():
    s = Stats(max_hp=1000, armor=DEFENSE_SCALE, resist=0)
    assert effective_hp(s, physical_share=1.0) == pytest.approx(2000)
    assert effective_hp(s, physical_share=0.0) == pytest.approx(1000)
    with pytest.raises(ValueError):
        Stats.from_dict({"speed": 1})


# ---- the shop ------------------------------------------------------------------------------

def test_every_pair_of_basics_makes_a_rare_and_every_pair_of_rares_a_legendary():
    assert len(I.basics()) == 12
    assert len(I.rares()) == 66
    assert len(I.catalogue()) == 12 + 66 + 66 * 65 // 2
    assert I.rare_of("keen_lens", "iron_edge") is I.rare_of("iron_edge", "keen_lens")
    with pytest.raises(ValueError):
        I.rare_of("iron_edge", "iron_edge")


def test_combined_items_are_better_than_their_parts():
    for it in I.catalogue().values():
        if not it.components:
            continue
        a, b = (I.item(comp) for comp in it.components)
        parts = a.stats + b.stats
        for name, value in it.stats.nonzero().items():
            assert value > getattr(parts, name)           # upgraded, not just added
        assert it.cost > a.cost + b.cost                   # combining costs a fee
        assert set(it.stats.nonzero()) == set(parts.nonzero())


def test_buying_uses_owned_components():
    inv = I.Inventory()
    gold = inv.buy("iron_edge", 1000)
    assert gold == 700 and inv.items == ["iron_edge"]
    rare = I.rare_of("iron_edge", "keen_lens")
    price, used = inv.price(rare.id)
    assert used == ["iron_edge"] and price == rare.cost - 300
    gold = inv.buy(rare.id, 5000)
    assert inv.items == [rare.id] and gold == 5000 - (rare.cost - 300)
    with pytest.raises(ValueError):
        inv.buy(I.rare_of("heart_stone", "plated_vest").id, 10)


def test_six_slots():
    inv = I.Inventory(["iron_edge"] * 6)
    assert not inv.can_buy("keen_lens", 10_000)
    # a combined item that uses owned parts still fits
    assert inv.can_buy(I.rare_of("iron_edge", "keen_lens").id, 10_000)
    with pytest.raises(ValueError):
        I.Inventory(["iron_edge"] * 7)


# ---- heroes ------------------------------------------------------------------------------

def test_roster():
    assert H.problems() == []
    roles = {r: [h for h in H.HEROES if h.role == r] for r in H.ROLES}
    assert all(len(v) >= 4 for v in roles.values())
    assert {h.damage for h in H.HEROES} == {"physical", "magic"}


def test_roles_start_strong_in_their_stats():
    def mean(role, stat):
        hs = [h for h in H.HEROES if h.role == role]
        return sum(getattr(h.base, stat) for h in hs) / len(hs)
    assert mean("tank", "max_hp") > max(mean(r, "max_hp") for r in ("support", "dps", "burst"))
    assert mean("tank", "armor") > mean("dps", "armor") and mean("tank", "resist") > mean("burst", "resist")
    assert mean("dps", "attack_speed") > max(mean(r, "attack_speed") for r in ("tank", "support", "burst"))
    assert mean("support", "max_energy") > mean("dps", "max_energy")
    burst_power = sum(max(h.base.attack, h.base.magic) for h in H.HEROES if h.role == "burst") / 6
    assert burst_power > mean("tank", "attack")


def test_team_level_and_ultimate():
    h = H.hero("Ravik")
    assert h.stats(3).attack == pytest.approx(h.base.attack * (1 + 3 * H.LEVEL_GROWTH))
    assert h.stats(3).attack_speed == h.base.attack_speed              # only the growing stats grow
    assert h.ultimate not in h.usable(0) and h.ultimate in h.usable(1)
    with pytest.raises(ValueError):
        h.stats(6)
    assert h.stats(0).crit_chance == pytest.approx(h.base.crit_chance + 0.15)   # passive


# ---- duels -----------------------------------------------------------------------------

def test_duels_are_reproducible_and_fair():
    a, b = H.hero("Ravik"), H.hero("Kestrel")
    assert D.duel(a, b, seed=7) == D.duel(a, b, seed=7)
    mirror = D.duel(a, a, seed=3)
    assert mirror.damage[0] == pytest.approx(mirror.damage[1]) or mirror.crits[0] != mirror.crits[1]


def test_full_critical_chance_crits_every_attack():
    crit = I.legendary_of(I.rare_of("iron_edge", "keen_lens").id, I.rare_of("quick_gloves", "keen_lens").id)
    assert crit.stats.crit_chance == pytest.approx((0.125 + 0.125) * I.LEGENDARY_UPGRADE)
    r = D.duel(H.hero("Ravik"), H.hero("Brontar"), items_a=[crit.id] * 4, seed=2)     # well over 100 %
    assert r.crits[0] == r.attacks[0] > 0


def test_items_and_levels_win_duels():
    a, b = H.hero("Solenne"), H.hero("Ravik")
    base = D.win_rate(a, b, n=20)[0]
    kit = [I.rare_of("iron_edge", "keen_lens").id, I.rare_of("quick_gloves", "leech_fang").id]
    assert D.win_rate(a, b, n=20, items_a=kit)[0] > base
    assert D.win_rate(a, b, n=20, level_a=3)[0] > base


def test_lifesteal_heals_and_stuns_stop_attacks():
    plain = D.duel(H.hero("Dorvan"), H.hero("Brontar"), seed=1)
    fang = D.duel(H.hero("Dorvan"), H.hero("Brontar"), seed=1, items_a=["leech_fang"] * 3)
    assert fang.hp_left[0] > plain.hp_left[0] or fang.winner == "Dorvan" != plain.winner
    # a stunned hero cannot attack: Talwyn opens with a stun, Pembri does not
    free = D.duel(H.hero("Ravik"), H.hero("Pembri"), seed=1, max_time=1.1)
    stunned = D.duel(H.hero("Ravik"), H.hero("Talwyn"), seed=1, max_time=1.1)
    assert stunned.attacks[0] < free.attacks[0]


def test_every_pair_can_duel():
    for a, b in itertools.combinations(H.HEROES, 2):
        r = D.duel(a, b, 1, 1, seed=1)
        assert r.time > 0 and (r.winner in (a.name, b.name, None))


# ---- command line -------------------------------------------------------------------------

def test_cli(capsys):
    assert main(["heroes", "--role", "tank"]) == 0
    assert "Brontar" in capsys.readouterr().out
    assert main(["hero", "Pyrelle", "--level", "2", "--items", "ember_tome,sand_charm"]) == 0
    assert "magic power" in capsys.readouterr().out
    assert main(["items", "--tier", "rare"]) == 0
    assert main(["combine", "iron_edge", "keen_lens"]) == 0
    assert "Iron Lens" in capsys.readouterr().out
    assert main(["duel", "Ravik", "Kestrel", "--repeat", "5"]) == 0
    assert "duels" in capsys.readouterr().out
    assert main(["hero", "Nobody"]) == 2
