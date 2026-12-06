import random
import re
import unittest

from BaseClasses import CollectionState, ItemClassification
from test.bases import WorldTestBase
from test.general import gen_steps, setup_multiworld, setup_solo_multiworld
from worlds.AutoWorld import AutoWorldRegister, call_all

from .. import BOARD_SEEDS
from ..stage_seeds import pairs_for_level, pick_stage_seeds
from ..variants import MIN_VARIANT_PAIRS, assign_level_variants, compatible


def placed_names(mw, player):
    """Names of the player's items: those in the pool plus the ones already placed in a location."""
    names = {i.name for i in mw.itempool if i.player == player}
    names |= {l.item.name for l in mw.get_locations(player) if l.item is not None and l.item.player == player}
    return names


class FlowTestBase(WorldTestBase):
    game = "APFlowFree"

    def reaches(self, loc, *names):
        """Whether loc is reachable holding exactly these items (and the starting inventory), without
        picking up variant items the generator already placed in locations."""
        from BaseClasses import CollectionState
        state = CollectionState(self.multiworld)
        flat = [n for x in names for n in ([x] if isinstance(x, str) else x)]
        for n in flat:
            state.collect(self.world.create_item(n), True)
        return state.can_reach(loc, "Location", self.player)


class TestSanity2Check2NeedsBothHalves(FlowTestBase):
    options = {"stage_sanity": 2, "levels": 5, "stages_per_level": 10}

    def test_check2_rule(self):
        loc = "Complete Level 3 Check 2"
        self.collect_by_name("Level 3 Stages Second Half")
        self.assertFalse(self.can_reach_location(loc), "Check 2 reachable with Second Half only")
        self.remove(self.get_items_by_name("Level 3 Stages Second Half"))
        self.collect_by_name("Level 3 Stages First Half")
        self.assertFalse(self.can_reach_location(loc), "Check 2 reachable with First Half only")
        self.collect_by_name("Level 3 Stages Second Half")
        self.assertTrue(self.can_reach_location(loc))


class TestCreateItemClassification(FlowTestBase):
    options = {"stage_sanity": 3, "levels": 4, "stages_per_level": 4, "trap_percentage": 50,
               "solve_random_pipe_count": 2, "skip_puzzle_count": 2}

    def test_classification_by_name(self):
        w = self.world
        self.assertEqual(w.create_item("Level 5 Stages").classification, ItemClassification.progression)
        self.assertEqual(w.create_item("Level 2 Stages First Half").classification, ItemClassification.progression)
        self.assertEqual(w.create_item("Level 3 Stage 2").classification, ItemClassification.progression)
        self.assertEqual(w.create_item("Fog Trap").classification, ItemClassification.trap)
        self.assertEqual(w.create_item("Skip Puzzle").classification, ItemClassification.useful)
        self.assertEqual(w.create_item("Flow Bonus").classification, ItemClassification.filler)

    def test_filler_name(self):
        self.assertEqual(self.world.get_filler_item_name(), "Flow Bonus")

    def test_victory_event_has_no_id(self):
        self.assertNotIn("Complete All Levels", self.world.location_name_to_id)
        self.assertIsNone(self.multiworld.get_location("Complete All Levels", self.player).address)

    def test_pool_classifications(self):
        pool = [i for i in self.multiworld.itempool if i.player == self.player]
        for it in pool:
            self.assertEqual(it.classification, self.world.item_name_to_classification[it.name], it.name)


class TestSeedsDeterministic(FlowTestBase):
    def test_same_seed_same_puzzles(self):
        wt = AutoWorldRegister.world_types[self.game]
        a = setup_solo_multiworld(wt, seed=12345)
        b = setup_solo_multiworld(wt, seed=12345)
        c = setup_solo_multiworld(wt, seed=54321)
        sa = a.worlds[1].fill_slot_data()["seeds"]
        self.assertEqual(sa, b.worlds[1].fill_slot_data()["seeds"])
        self.assertNotEqual(sa, c.worlds[1].fill_slot_data()["seeds"])



class TestSmallBoardSeedDeck(FlowTestBase):
    # gentle curve keeps levels 1-3 at 3 pairs (5x5): 60 stages sharing ~200 possible boards.
    options = {"levels": 10, "stages_per_level": 20, "min_pairs": 3, "max_pairs": 12, "difficulty_curve": "gentle"}

    def small_seeds(self, seeds, pairs):
        nl = self.world.options.levels.value
        return [s for lvl in range(1, nl + 1)
                if pairs_for_level(lvl, nl, 3, 12, "gentle") == pairs for s in seeds[f"Level {lvl}"]]

    def test_small_levels_use_distinct_listed_boards(self):
        small = self.small_seeds(self.world.fill_slot_data()["seeds"], 3)
        self.assertEqual(len(small), 60)
        self.assertEqual(len(set(small)), len(small), "a 5x5 board repeats before the list ran out")
        self.assertTrue(set(small) <= set(BOARD_SEEDS[3]))

    def test_large_levels_still_random(self):
        seeds = self.world.fill_slot_data()["seeds"]
        self.assertFalse(set(seeds["Level 10"]) <= set(BOARD_SEEDS[3]) | set(BOARD_SEEDS[4]))
        self.assertTrue(all(100000000 <= s <= 999999999 for s in seeds["Level 10"]))


class TestSeedDeckDealing(unittest.TestCase):
    def test_no_repeats_until_list_runs_out(self):
        n = len(BOARD_SEEDS[3])
        seeds = pick_stage_seeds(random.Random(7), 20, 20, 3, 3, "linear", BOARD_SEEDS)
        flat = [s for lvl in range(1, 21) for s in seeds[f"Level {lvl}"]]
        self.assertEqual(sorted(flat[:n]), sorted(BOARD_SEEDS[3]), "first pass is not the whole list once")
        rest = flat[n:]
        self.assertEqual(len(set(rest)), len(rest), "second pass repeats within itself")

    def test_deterministic(self):
        a = pick_stage_seeds(random.Random(99), 10, 10, 3, 12, "linear", BOARD_SEEDS)
        self.assertEqual(a, pick_stage_seeds(random.Random(99), 10, 10, 3, 12, "linear", BOARD_SEEDS))
        self.assertNotEqual(a, pick_stage_seeds(random.Random(100), 10, 10, 3, 12, "linear", BOARD_SEEDS))

    def test_pairs_for_level(self):
        self.assertEqual([pairs_for_level(lvl, 10, 3, 12, "linear") for lvl in range(1, 11)], list(range(3, 13)))
        self.assertEqual([pairs_for_level(lvl, 10, 3, 12, "gentle") for lvl in (1, 3, 4)], [3, 3, 4])
        self.assertEqual(pairs_for_level(1, 1, 5, 9, "steep"), 5)

# Full generation (fill + beatability) across sanity x goal combinations.
for _san in (1, 2, 3):
    for _goal in (1, 2, 3):
        for _start in (1, 3):
            _name = f"TestGen_s{_san}_g{_goal}_start{_start}"
            globals()[_name] = type(_name, (FlowTestBase,), {
                "options": {"stage_sanity": _san, "goal": _goal, "starting_levels": _start,
                            "levels": 6, "stages_per_level": 5, "trap_percentage": 30},
            })


# ---------------- Variants ----------------
ALL_VARIANTS = ["Holes", "Walls", "Rectangular", "Hexes", "Warps", "Bridges"]


class TestIdsStable(FlowTestBase):
    def test_existing_ids(self):
        ids = self.world.item_name_to_id
        self.assertEqual(ids["Level 2 Stages"], 11002)
        self.assertEqual(ids["Level 1 Stages"], 10000)   # the stage-sanity table reuses this name
        self.assertEqual(ids["Level 3 Stages First Half"], 12004)
        self.assertEqual(ids["Level 2 Stage 1"], 10021)
        self.assertEqual(ids["Flow Bonus"], 13000)
        self.assertEqual(ids["Grayscale Trap"], 14004)
        self.assertEqual(ids["Skip Puzzle"], 15002)
        locs = self.world.location_name_to_id
        self.assertEqual(locs["Complete Level 1"], 110001)
        self.assertEqual(locs["Complete Level 20 Check 2"], 111020)
        self.assertEqual(locs["Level 20 Stage 20 Complete"], 100399)
        self.assertTrue(all(v < 3_000_000 for v in locs.values()))

    def test_old_variant_ids_stay_unused(self):
        # The variant unlock items (16001-16006) and the variant bonus checks (3_000_000+) are gone. Their ids
        # stay unused, so nothing new reads as one of them in a seed made before.
        ids = self.world.item_name_to_id
        self.assertFalse(set(range(16001, 16007)) & set(ids.values()))
        self.assertFalse([k for k in ids if k.endswith(" Boards")])
        self.assertFalse([k for k in self.world.location_name_to_id if " Bonus" in k])
        self.assertNotIn("Variant Boards", self.world.item_name_groups)
        # Everything outside the stage bands (1_000_000+, 2_000_000+ and the 4_200_000+ blocks) stays below them.
        stage_item = re.compile(r"Level \d+ (Stage \d+|Stages \d+-\d+)$")
        self.assertTrue(all(i < 1_000_000 for k, i in ids.items() if not stage_item.match(k)))


class TestRaisedCaps(FlowTestBase):
    """50 levels x 100 stages, with every id that existed before the caps went up left alone."""

    def test_option_caps(self):
        self.assertEqual(self.world.options.levels.range_end, 50)
        self.assertEqual(self.world.options.stages_per_level.range_end, 100)
        self.assertEqual(self.world.options.starting_levels.range_end, 50)

    def test_legacy_ids_unchanged(self):
        # The original formulas, written out again here on purpose.
        items = self.world.item_name_to_id
        locs = self.world.location_name_to_id
        for lvl in range(1, 21):
            if lvl > 1:   # "Level 1 Stages" is 10000 in the name table (shared with stage sanity 3)
                self.assertEqual(items[f"Level {lvl} Stages"], 11000 + lvl)
            self.assertEqual(items[f"Level {lvl} Stages First Half"], 12000 + (lvl - 1) * 2)
            self.assertEqual(items[f"Level {lvl} Stages Second Half"], 12000 + (lvl - 1) * 2 + 1)
            self.assertEqual(locs[f"Complete Level {lvl}"], 110000 + lvl)
            self.assertEqual(locs[f"Complete Level {lvl} Check 2"], 111000 + lvl)
            for stg in range(1, 21):
                self.assertEqual(locs[f"Level {lvl} Stage {stg} Complete"], 100000 + (lvl - 1) * 20 + (stg - 1))
                if lvl >= 2:
                    self.assertEqual(items[f"Level {lvl} Stage {stg}"], 10000 + (lvl - 1) * 20 + stg)

    def test_new_bands(self):
        items = self.world.item_name_to_id
        locs = self.world.location_name_to_id
        self.assertEqual(items["Level 21 Stage 1"], 1_000_000 + 21 * 1000 + 1)
        self.assertEqual(items["Level 2 Stage 21"], 1_000_000 + 2 * 1000 + 21)
        self.assertEqual(items["Level 50 Stage 100"], 1_050_100)
        self.assertEqual(locs["Level 21 Stage 1 Complete"], 2_000_000 + 21 * 1000 + 1)
        self.assertEqual(locs["Level 2 Stage 21 Complete"], 2_002_021)
        self.assertEqual(locs["Level 50 Stage 100 Complete"], 2_050_100)
        self.assertEqual(locs["Complete Level 50"], 110050)
        self.assertEqual(locs["Complete Level 50 Check 2"], 111050)
        self.assertEqual(items["Level 50 Stages"], 11050)
        self.assertEqual(items["Level 50 Stages Second Half"], 12099)

    def test_no_collisions_and_counts(self):
        items = self.world.item_name_to_id
        locs = self.world.location_name_to_id
        self.assertEqual(len(set(items.values())), len(items))
        self.assertEqual(len(set(locs.values())), len(locs))
        # 49 levels (2-50) x 100 stage items, 50 level items ("Level 1 Stages" is shared with the
        # stage-sanity table), 100 half items, 1 filler, 4 traps, 2 helpers, and 380 unlock blocks per
        # level for Stage Unlock Block Size (see TestBlockIds)
        self.assertEqual(len(items), 49 * 100 + 50 + 100 + 1 + 4 + 2 + 49 * 380)
        self.assertEqual(len(locs), 50 * 100 + 50 + 50)

    def test_lookup_tables_are_complete(self):
        self.assertIn("Level 50 Stage 100", self.world.item_name_to_id)
        self.assertNotIn("Level 51 Stage 1", self.world.item_name_to_id)
        self.assertNotIn("Level 1 Stage 1", self.world.item_name_to_id)


class TestStageSeedsUnchanged(unittest.TestCase):
    def test_golden_digests(self):
        import hashlib
        import json
        # Taken from the code before the caps changed; any edit to how seeds are drawn breaks these.
        for args, want in (
            ((7, 20, 20, 3, 12, "linear"), "1bed886ab9141f04"),
            ((99, 10, 10, 3, 12, "gentle"), "e786d1b2094afdb4"),
            ((5, 20, 20, 3, 20, "steep"), "4564b9cdca8636ea"),
        ):
            seeds = pick_stage_seeds(random.Random(args[0]), *args[1:], BOARD_SEEDS)
            got = hashlib.sha256(json.dumps(seeds, sort_keys=True).encode()).hexdigest()[:16]
            self.assertEqual(got, want, args)


class TestNoVariantsByDefault(FlowTestBase):
    options = {"levels": 10, "stages_per_level": 5}

    def test_slot_data_unchanged(self):
        sd = self.world.fill_slot_data()
        for key in ("variants", "variant_table", "variant_items"):
            self.assertNotIn(key, sd)
        pool = [i.name for i in self.multiworld.itempool if i.player == self.player]
        self.assertFalse([n for n in pool if n.endswith(" Boards")])


class TestVariantsLeaveSeedsAlone(FlowTestBase):
    def test_same_stage_seeds_with_or_without_variants(self):
        wt = AutoWorldRegister.world_types[self.game]
        base = {"levels": 10, "stages_per_level": 6, "trap_percentage": 50, "solve_random_pipe_count": 3}
        plain = setup_multiworld(wt, seed=777, options=base).worlds[1]
        mixed = setup_multiworld(wt, seed=777, options={**base, "puzzle_variants": ALL_VARIANTS}).worlds[1]
        self.assertEqual(plain.fill_slot_data()["seeds"], mixed.fill_slot_data()["seeds"])
        self.assertIn("variants", mixed.fill_slot_data())

    def test_same_seed_same_variants(self):
        wt = AutoWorldRegister.world_types[self.game]
        opts = {"levels": 12, "stages_per_level": 3, "puzzle_variants": ALL_VARIANTS, "combine_variants": True}
        a = setup_multiworld(wt, seed=99, options=opts).worlds[1].fill_slot_data()
        b = setup_multiworld(wt, seed=99, options=opts).worlds[1].fill_slot_data()
        c = setup_multiworld(wt, seed=98, options=opts).worlds[1].fill_slot_data()
        self.assertEqual((a["variant_table"], a["variants"]), (b["variant_table"], b["variants"]))
        self.assertNotEqual((a["variant_table"], a["variants"]), (c["variant_table"], c["variants"]))


class TestVariantPlacement(unittest.TestCase):
    def test_small_and_first_levels_stay_classic(self):
        v = assign_level_variants(random.Random(1), 10, 3, 12, "linear", set(ALL_VARIANTS), False, True)
        for lvl in range(1, 11):
            pairs = pairs_for_level(lvl, 10, 3, 12, "linear")
            if lvl == 1 or pairs < MIN_VARIANT_PAIRS:
                self.assertEqual(v[lvl], "", f"Level {lvl} should be classic")
            else:
                self.assertTrue(v[lvl], f"Level {lvl} should have a variant")

    def test_classic_first_off(self):
        v = assign_level_variants(random.Random(1), 10, 6, 12, "linear", {"Warps"}, False, False)
        self.assertEqual(v[1], "warps")

    def test_dealt_evenly(self):
        v = assign_level_variants(random.Random(3), 20, 5, 5, "linear", set(ALL_VARIANTS), False, False)
        counts = [list(v.values()).count(f) for f in ("hex", "holes", "rect", "walls", "warps", "bridges")]
        self.assertLessEqual(max(counts) - min(counts), 1)

    def test_deterministic(self):
        a = assign_level_variants(random.Random(5), 20, 3, 20, "linear", set(ALL_VARIANTS), True, True)
        self.assertEqual(a, assign_level_variants(random.Random(5), 20, 3, 20, "linear", set(ALL_VARIANTS), True, True))

    def test_combos_compatible(self):
        for seed in range(30):
            v = assign_level_variants(random.Random(seed), 20, 5, 12, "linear", set(ALL_VARIANTS), True, False)
            for s in v.values():
                parts = s.split("+") if s else []
                self.assertLessEqual(len(parts), 2)
                if len(parts) == 2:
                    self.assertTrue(compatible(*parts), s)


class TestVariantLevelsOpenWithStageItems(FlowTestBase):
    """Variants are only board styles: a variant level opens with its level or stage unlock items alone."""
    options = {"stage_sanity": 1, "levels": 6, "stages_per_level": 3, "min_pairs": 3, "max_pairs": 8,
               "puzzle_variants": ["Hexes"], "starting_levels": 2}

    def test_level_needs_only_its_stages(self):
        self.assertEqual(self.world.level_variants[3], "hex")
        self.assertFalse(self.reaches("Complete Level 3"))
        self.assertTrue(self.reaches("Complete Level 3", "Level 3 Stages"))

    def test_no_variant_items_or_bonus_checks(self):
        names = placed_names(self.multiworld, self.player)
        names |= {i.name for i in self.multiworld.precollected_items[self.player]}
        self.assertFalse([n for n in names if n.endswith(" Boards")])
        self.assertFalse([l for l in self.multiworld.get_locations(self.player) if " Bonus" in l.name])

    def test_slot_data(self):
        sd = self.world.fill_slot_data()
        self.assertEqual(sd["variant_table"], ["", "hex"])
        self.assertEqual(sd["variants"]["Level 2"], [0, 0, 0])
        self.assertEqual(sd["variants"]["Level 3"], [1, 1, 1])
        self.assertNotIn("variant_items", sd)
        self.assertNotIn("bonus_levels", sd)


class TestVariantLevelsSanity2(FlowTestBase):
    options = {"stage_sanity": 2, "levels": 5, "stages_per_level": 4, "min_pairs": 6, "max_pairs": 9,
               "puzzle_variants": ["Bridges"], "starting_levels": 1}

    def test_level_checks_need_only_halves(self):
        self.assertEqual(self.world.level_variants[3], "bridges")
        self.assertTrue(self.reaches("Complete Level 3", "Level 3 Stages First Half"))
        self.assertFalse(self.reaches("Complete Level 3 Check 2", "Level 3 Stages First Half"))
        self.assertTrue(self.reaches("Complete Level 3 Check 2", "Level 3 Stages First Half", "Level 3 Stages Second Half"))


class TestVariantLevelsSanity3(FlowTestBase):
    options = {"stage_sanity": 3, "levels": 4, "stages_per_level": 3, "min_pairs": 6, "max_pairs": 9,
               "puzzle_variants": ["Warps"], "starting_levels": 1}

    def test_stage_needs_only_its_item(self):
        self.assertEqual(self.world.level_variants[2], "warps")
        self.assertFalse(self.reaches("Level 2 Stage 2 Complete"))
        self.assertTrue(self.reaches("Level 2 Stage 2 Complete", "Level 2 Stage 2"))


class TestOldVariantUnlockItemsOption(unittest.TestCase):
    """Variant Unlock Items is gone but still accepted, hidden, so option files that set it keep working. Either
    value gives the same world."""

    def test_either_value_same_world(self):
        from Fill import distribute_items_restrictive
        from Options import Visibility
        wt = AutoWorldRegister.world_types["APFlowFree"]
        self.assertEqual(wt.options_dataclass.type_hints["variant_unlock_items"].visibility, Visibility.none)
        opts = {"stage_sanity": 3, "levels": 6, "stages_per_level": 4, "puzzle_variants": ALL_VARIANTS,
                "combine_variants": True, "min_pairs": 5, "max_pairs": 9}
        worlds = []
        for value in (True, False, "true", 0):
            mw = setup_multiworld(wt, seed=99, options={**opts, "variant_unlock_items": value})
            distribute_items_restrictive(mw)
            worlds.append(({l.name: l.item.name for l in mw.get_locations(1)}, mw.worlds[1].fill_slot_data()))
        for w in worlds[1:]:
            self.assertEqual(w, worlds[0])


# Full generation (fill + beatability) with every variant on, across sanity x goal x combine.
for _san in (1, 2, 3):
    for _goal in (1, 2, 3):
        for _combine in (False, True):
            _name = f"TestGenVariants_s{_san}_g{_goal}_c{int(_combine)}"
            globals()[_name] = type(_name, (FlowTestBase,), {
                "options": {"stage_sanity": _san, "goal": _goal, "levels": 8, "stages_per_level": 4,
                            "min_pairs": 3, "max_pairs": 12, "starting_levels": 2, "trap_percentage": 30,
                            "puzzle_variants": ALL_VARIANTS, "combine_variants": _combine},
            })
# Tight pools: one stage per level.
for _san in (1, 2):
    _name = f"TestGenVariantsTight_s{_san}"
    globals()[_name] = type(_name, (FlowTestBase,), {
        "options": {"stage_sanity": _san, "levels": 3, "stages_per_level": 1, "min_pairs": 6, "max_pairs": 6,
                    "starting_levels": 1, "classic_first_level": False, "puzzle_variants": ALL_VARIANTS},
    })


def _make_goal_rule_test(san, variants):
    def check(self):
        # Goal 1: victory is reachable exactly when every location is, whichever one item is missing.
        from BaseClasses import CollectionState
        locs = [l for l in self.world.progression_locations if l != "Complete All Levels"]
        pool = [i for i in self.multiworld.itempool if i.player == self.player]
        pool += [l.item for l in self.multiworld.get_locations(self.player)
                 if l.item is not None and l.item.code is not None and l.item.player == self.player]
        for skip in [None] + sorted({i.name for i in pool if i.advancement}):
            state = CollectionState(self.multiworld)
            for it in pool:
                if it.name != skip:
                    state.collect(it, True)
            want = all(state.can_reach(l, "Location", self.player) for l in locs)
            self.assertEqual(state.can_reach("Complete All Levels", "Location", self.player), want, skip)
            if skip is None:
                self.assertTrue(want)
    name = f"TestGoalRuleAllLocs_s{san}_{'var' if variants else 'plain'}"
    globals()[name] = type(name, (FlowTestBase,), {
        "options": {"stage_sanity": san, "levels": 6, "stages_per_level": 4, "starting_levels": 2,
                    "min_pairs": 5, "max_pairs": 12, "puzzle_variants": variants, "classic_first_level": False},
        "test_goal_rule_equivalence": check,
    })


for _san in (1, 2, 3):
    _make_goal_rule_test(_san, set())
    _make_goal_rule_test(_san, {"Holes", "Hexes", "Warps"})

class TestFillWithVariants(unittest.TestCase):
    """Real fill (not just the logic checks) across sanity x starting levels x combine x seeds."""

    def test_fill_succeeds(self):
        from Fill import distribute_items_restrictive
        wt = AutoWorldRegister.world_types["APFlowFree"]
        bad = []
        for san in (1, 2, 3):
            for start in (1, 2, 3):
                for combine in (False, True):
                    for seed in range(1, 201):
                        opts = {"stage_sanity": san, "levels": 8 + seed % 5, "stages_per_level": 3,
                                "min_pairs": 3, "max_pairs": 12, "starting_levels": start,
                                "puzzle_variants": ALL_VARIANTS, "combine_variants": combine,
                                "trap_percentage": 30}
                        mw = setup_multiworld(wt, seed=seed, options=opts)
                        try:
                            distribute_items_restrictive(mw)
                        except Exception as e:
                            w = mw.worlds[1]
                            bad.append((san, start, combine, seed, w.level_variants, str(e)[:600]))
        self.maxDiff = None
        self.assertEqual([b[:4] for b in bad], [], f"{len(bad)} failed")


class TestFillPinnedSeeds(unittest.TestCase):
    """Seeds that once dead-ended in the fill."""

    def test_sanity1_combined_two_starting_levels(self):
        from Fill import distribute_items_restrictive
        wt = AutoWorldRegister.world_types["APFlowFree"]
        mw = setup_multiworld(wt, seed=55676875133900520626, options={
            "stage_sanity": 1, "goal": 1, "levels": 8, "stages_per_level": 4, "min_pairs": 3, "max_pairs": 12,
            "starting_levels": 2, "trap_percentage": 30, "puzzle_variants": ALL_VARIANTS, "combine_variants": True})
        distribute_items_restrictive(mw)


class TestUniversalTrackerRebuild(unittest.TestCase):
    """Universal Tracker rebuilds the world under a different multiworld seed, from the slot data."""
    options = {"stage_sanity": 3, "levels": 8, "stages_per_level": 3, "min_pairs": 5, "max_pairs": 8,
               "puzzle_variants": ALL_VARIANTS, "combine_variants": True, "starting_levels": 2}

    def rebuild(self, slot_data, seed, steps=gen_steps):
        wt = AutoWorldRegister.world_types["APFlowFree"]
        mw = setup_multiworld(wt, steps=(), seed=seed)  # default options, like a tracker with no YAML
        mw.re_gen_passthrough = {"APFlowFree": wt.interpret_slot_data(slot_data)}
        for step in steps:
            call_all(mw, step)
        return mw.worlds[1]

    def test_variants_and_logic_follow_slot_data(self):
        wt = AutoWorldRegister.world_types["APFlowFree"]
        real = setup_multiworld(wt, seed=4242, options=self.options).worlds[1]
        slot_data = real.fill_slot_data()
        variant_levels = [L for L, v in real.level_variants.items() if v and L > 2]
        self.assertTrue(variant_levels)

        # Without the passthrough a different seed rolls different variants, which is the bug being guarded.
        plain = setup_multiworld(wt, seed=999, options=self.options).worlds[1]
        self.assertNotEqual(plain.level_variants, real.level_variants)

        tracker = self.rebuild(slot_data, seed=999)
        self.assertEqual(tracker.level_variants, real.level_variants)
        self.assertEqual(tracker.options.levels.value, 8)
        self.assertEqual(tracker.options.starting_levels.value, 2)

        # A variant level is in logic with its stage items alone, the same as in the real world.
        mw = tracker.multiworld
        for L in variant_levels:
            loc = mw.get_location(f"Level {L} Stage 1 Complete", 1)
            state = CollectionState(mw)
            self.assertFalse(state.can_reach(loc, "Location", 1), L)
            state.collect(tracker.create_item(f"Level {L} Stage 1"), True)
            self.assertTrue(state.can_reach(loc, "Location", 1), L)

    def test_all_classic_slot_data(self):
        wt = AutoWorldRegister.world_types["APFlowFree"]
        real = setup_multiworld(wt, seed=5, options={"levels": 4, "stages_per_level": 2}).worlds[1]
        slot_data = real.fill_slot_data()
        self.assertNotIn("variants", slot_data)
        tracker = self.rebuild(slot_data, seed=77)
        self.assertEqual(tracker.level_variants, {L: "" for L in range(1, 5)})


# ---------------------------------------------------------------------------------------------------
# Stage Unlock Block Size (Stage Sanity 3): one unlock item opens a block of stages.
# ---------------------------------------------------------------------------------------------------
from ..Items import MAX_BLOCK_SIZE, block_item_id, block_item_name, stage_blocks  # noqa: E402


class TestBlockIds(FlowTestBase):
    # Digests of every (name, id) pair that existed before the block items: items and locations. Taken again
    # when the variant unlock items and bonus checks went: the same pairs as before, minus those (checked
    # against the old tables then), so every id that is left kept its value.
    PRE_BLOCK_ITEMS = ("6efdef10f62917bb07bae0ed3434c8ffa0573411fb86526688e84993fd589910", 5057)
    LOCATIONS = ("4c0cc0c42fd34b72b08af5d24b529913ad9f402d869efe2d12da5b1c29f8e260", 5100)
    BLOCK_NAME = re.compile(r"Level (\d+) Stages (\d+)-(\d+)$")

    @staticmethod
    def digest(d):
        import hashlib
        import json
        return hashlib.sha256(json.dumps(sorted(d.items())).encode()).hexdigest(), len(d)

    def test_existing_ids_pinned(self):
        items = {k: v for k, v in self.world.item_name_to_id.items() if not self.BLOCK_NAME.match(k)}
        self.assertEqual(self.digest(items), self.PRE_BLOCK_ITEMS)
        self.assertEqual(self.digest(dict(self.world.location_name_to_id)), self.LOCATIONS)

    def test_block_band(self):
        ids = self.world.item_name_to_id
        self.assertEqual(ids["Level 2 Stages 1-2"], 4_201_002)
        self.assertEqual(ids["Level 4 Stages 1-5"], 4_401_005)
        self.assertEqual(ids["Level 4 Stages 96-100"], 4_496_100)
        self.assertEqual(ids["Level 50 Stages 91-100"], 9_091_100)
        blocks = {k: v for k, v in ids.items() if self.BLOCK_NAME.match(k)}
        others = set(ids.values()) - set(blocks.values())
        self.assertEqual(len(blocks), 49 * 380)
        self.assertTrue(all(4_200_000 < v < 10_000_000 for v in blocks.values()))
        self.assertTrue(all(v < 4_000_000 for v in others))
        self.assertEqual(len(set(ids.values())), len(ids))
        for name, i in blocks.items():
            L, a, b = map(int, self.BLOCK_NAME.match(name).groups())
            self.assertEqual(i, 4_000_000 + L * 100_000 + a * 1000 + b, name)
            self.assertTrue(2 <= L <= 50 and 1 <= a < b <= 100 and b - a < MAX_BLOCK_SIZE, name)
            self.assertEqual(self.world.item_name_to_classification[name], ItemClassification.progression)

    def test_every_block_has_an_item(self):
        ids = self.world.item_name_to_id
        for size in range(1, MAX_BLOCK_SIZE + 1):
            for stages in range(1, 101):
                for a, b in stage_blocks(stages, size):
                    self.assertEqual(ids[block_item_name(50, a, b)], block_item_id(50, a, b) if a < b
                                     else ids[f"Level 50 Stage {a}"])
        self.assertNotIn("Level 1 Stages 1-5", ids)
        self.assertEqual(self.world.options.stage_unlock_block_size.range_end, MAX_BLOCK_SIZE)


class TestStageBlocks(unittest.TestCase):
    def test_blocks(self):
        self.assertEqual(stage_blocks(12, 5), [(1, 5), (6, 10), (11, 12)])
        self.assertEqual(stage_blocks(11, 5), [(1, 5), (6, 10), (11, 11)])
        self.assertEqual(stage_blocks(10, 5), [(1, 5), (6, 10)])
        self.assertEqual(stage_blocks(3, 1), [(1, 1), (2, 2), (3, 3)])
        self.assertEqual(stage_blocks(3, 10), [(1, 3)])
        self.assertEqual(block_item_name(4, 1, 5), "Level 4 Stages 1-5")
        self.assertEqual(block_item_name(4, 11, 11), "Level 4 Stage 11")


class TestBlockSizeDefaultUnchanged(unittest.TestCase):
    """Block size 1 (explicit or left out) gives today's items, slot data and placements."""

    def test_same_world(self):
        from Fill import distribute_items_restrictive
        wt = AutoWorldRegister.world_types["APFlowFree"]
        opts = {"stage_sanity": 3, "levels": 6, "stages_per_level": 5, "starting_levels": 2, "trap_percentage": 40,
                "puzzle_variants": ALL_VARIANTS, "combine_variants": True, "min_pairs": 3, "max_pairs": 12}
        worlds = []
        for extra in ({}, {"stage_unlock_block_size": 1}):
            mw = setup_multiworld(wt, seed=31337, options={**opts, **extra})
            distribute_items_restrictive(mw)
            worlds.append(mw)
        a, b = ({l.name: l.item.name for l in mw.get_locations(1)} for mw in worlds)
        self.assertEqual(a, b)
        self.assertEqual(worlds[0].worlds[1].fill_slot_data(), worlds[1].worlds[1].fill_slot_data())
        self.assertNotIn("stage_unlock_block_size", worlds[0].worlds[1].fill_slot_data())
        names = placed_names(worlds[0], 1)
        stage_items = {f"Level {L} Stage {S}" for L in range(3, 7) for S in range(1, 6)}
        self.assertEqual({n for n in names if re.match(r"Level \d+ Stages? \d", n)}, stage_items)

    def test_ignored_off_sanity_3(self):
        wt = AutoWorldRegister.world_types["APFlowFree"]
        for san in (1, 2):
            base = {"stage_sanity": san, "levels": 6, "stages_per_level": 5, "trap_percentage": 40}
            a = setup_multiworld(wt, seed=8, options=base)
            b = setup_multiworld(wt, seed=8, options={**base, "stage_unlock_block_size": 5})
            self.assertEqual(sorted(i.name for i in a.itempool), sorted(i.name for i in b.itempool))
            self.assertEqual(a.worlds[1].fill_slot_data(), b.worlds[1].fill_slot_data())


class TestBlockPartialLast(FlowTestBase):
    options = {"stage_sanity": 3, "levels": 4, "stages_per_level": 12, "stage_unlock_block_size": 5,
               "starting_levels": 1}

    def test_pool(self):
        names = [i.name for i in self.multiworld.itempool if i.player == self.player]
        for L in (2, 3, 4):
            for n in (f"Level {L} Stages 1-5", f"Level {L} Stages 6-10", f"Level {L} Stages 11-12"):
                self.assertEqual(names.count(n), 1, n)
        self.assertFalse([n for n in names if re.match(r"Level \d+ Stage \d+$", n)])
        # 48 stage checks hold 9 unlock items; the rest is filler.
        self.assertEqual(sum(1 for n in names if n == "Flow Bonus"), 4 * 12 - 9)
        self.assertEqual(self.world.fill_slot_data()["stage_unlock_block_size"], 5)

    def test_block_rules(self):
        self.assertTrue(self.reaches("Level 3 Stage 11 Complete", "Level 3 Stages 11-12"))
        self.assertTrue(self.reaches("Level 3 Stage 12 Complete", "Level 3 Stages 11-12"))
        self.assertFalse(self.reaches("Level 3 Stage 11 Complete", "Level 3 Stages 6-10"))
        self.assertTrue(self.reaches("Level 3 Stage 6 Complete", "Level 3 Stages 6-10"))
        self.assertFalse(self.reaches("Level 3 Stage 5 Complete", "Level 3 Stages 6-10"))
        self.assertFalse(self.reaches("Level 3 Stage 1 Complete", "Level 2 Stages 1-5"))
        self.assertTrue(self.reaches("Level 1 Stage 12 Complete"))

    def test_goal_needs_every_block(self):
        every = [f"Level {L} Stages {r}" for L in (2, 3, 4) for r in ("1-5", "6-10", "11-12")]
        self.assertTrue(self.reaches("Complete All Levels", every))
        for skip in every:
            self.assertFalse(self.reaches("Complete All Levels", [n for n in every if n != skip]), skip)

    def test_never_at_own_stages(self):
        for L in (2, 3, 4):
            for S in range(1, 13):
                loc = self.multiworld.get_location(f"Level {L} Stage {S} Complete", self.player)
                own = self.world.create_item(self.world.stage_item_name(L, S))
                self.assertFalse(loc.item_rule(own), loc.name)


class TestBlockSingleLast(FlowTestBase):
    options = {"stage_sanity": 3, "levels": 3, "stages_per_level": 11, "stage_unlock_block_size": 5}

    def test_last_block_is_the_stage_item(self):
        names = [i.name for i in self.multiworld.itempool if i.player == self.player]
        self.assertIn("Level 3 Stage 11", names)
        self.assertTrue(self.reaches("Level 3 Stage 11 Complete", "Level 3 Stage 11"))
        self.assertFalse(self.reaches("Level 3 Stage 10 Complete", "Level 3 Stage 11"))


class TestBlockVariants(FlowTestBase):
    options = {"stage_sanity": 3, "levels": 8, "stages_per_level": 7, "stage_unlock_block_size": 3,
               "min_pairs": 6, "max_pairs": 12, "puzzle_variants": ["Holes"], "starting_levels": 1}

    def test_block_alone_opens_variant_stages(self):
        L = next(L for L, v in self.world.level_variants.items() if v and L > 1)
        self.assertFalse(self.reaches(f"Level {L} Stage 5 Complete", f"Level {L} Stages 1-3"))
        self.assertTrue(self.reaches(f"Level {L} Stage 5 Complete", f"Level {L} Stages 4-6"))


# Full generation (fill + beatability) with unlock blocks, across block size x goal.
for _size in (2, 3, 5, 10):
    for _goal in (1, 2, 3):
        _name = f"TestGenBlocks_b{_size}_g{_goal}"
        globals()[_name] = type(_name, (FlowTestBase,), {
            "options": {"stage_sanity": 3, "stage_unlock_block_size": _size, "goal": _goal, "levels": 8,
                        "stages_per_level": 7 + _size % 3, "min_pairs": 3, "max_pairs": 12, "starting_levels": 2,
                        "trap_percentage": 30, "solve_random_pipe_count": 2, "puzzle_variants": ALL_VARIANTS,
                        "combine_variants": _goal == 2},
        })


def _make_block_goal_rule_test(size, variants):
    base = globals()["TestGoalRuleAllLocs_s3_" + ("var" if variants else "plain")]
    name = f"TestGoalRuleAllLocs_blocks{size}_{'var' if variants else 'plain'}"
    globals()[name] = type(name, (base,), {"options": {**base.options, "stages_per_level": 7,
                                                       "stage_unlock_block_size": size}})


for _size in (3, 5):
    _make_block_goal_rule_test(_size, set())
    _make_block_goal_rule_test(_size, {"Holes", "Hexes", "Warps"})


class TestFillWithBlocks(unittest.TestCase):
    """Real fill across block sizes x starting levels x combine x seeds."""

    def test_fill_succeeds(self):
        from Fill import distribute_items_restrictive
        wt = AutoWorldRegister.world_types["APFlowFree"]
        bad = []
        for size in (2, 3, 4, 10):
            for start in (1, 2):
                for combine in (False, True):
                    for seed in range(1, 41):
                        opts = {"stage_sanity": 3, "stage_unlock_block_size": size, "levels": 8 + seed % 5,
                                "stages_per_level": 3 + seed % 6, "min_pairs": 3, "max_pairs": 12,
                                "starting_levels": start, "puzzle_variants": ALL_VARIANTS,
                                "combine_variants": combine, "trap_percentage": 30}
                        mw = setup_multiworld(wt, seed=seed, options=opts)
                        try:
                            distribute_items_restrictive(mw)
                        except Exception as e:
                            bad.append((size, start, combine, seed, str(e)[:300]))
        self.assertEqual([b[:4] for b in bad], [], f"{len(bad)} failed")


class TestUniversalTrackerBlocks(unittest.TestCase):
    options = {**TestUniversalTrackerRebuild.options, "stages_per_level": 7, "stage_unlock_block_size": 3}
    rebuild = TestUniversalTrackerRebuild.rebuild

    def test_blocks_follow_slot_data(self):
        wt = AutoWorldRegister.world_types["APFlowFree"]
        real = setup_multiworld(wt, seed=4242, options=self.options).worlds[1]
        tracker = self.rebuild(real.fill_slot_data(), seed=999)
        self.assertEqual(tracker.block_size, 3)
        self.assertEqual(tracker.stage_blocks, [(1, 3), (4, 6), (7, 7)])
        self.assertEqual(tracker.level_variants, real.level_variants)
        mw = tracker.multiworld
        for L in range(3, 9):
            loc = mw.get_location(f"Level {L} Stage 5 Complete", 1)
            state = CollectionState(mw)
            state.collect(tracker.create_item(f"Level {L} Stages 1-3"), True)
            self.assertFalse(state.can_reach(loc, "Location", 1), L)
            state.collect(tracker.create_item(f"Level {L} Stages 4-6"), True)
            self.assertTrue(state.can_reach(loc, "Location", 1), L)

    def test_no_block_size_in_slot_data(self):
        wt = AutoWorldRegister.world_types["APFlowFree"]
        real = setup_multiworld(wt, seed=5, options={**self.options, "stage_unlock_block_size": 1}).worlds[1]
        sd = real.fill_slot_data()
        self.assertNotIn("stage_unlock_block_size", sd)
        self.assertEqual(self.rebuild(sd, seed=6).block_size, 1)


class TestStageSanityText(unittest.TestCase):
    def test_item_names_in_option_text_exist(self):
        # The option text goes into the YAML template, so every item name it quotes must be a real one.
        from ..Options import StageSanity
        world = AutoWorldRegister.world_types["APFlowFree"]
        quoted = re.findall(r"'(Level N [^']+)'", StageSanity.__doc__)
        self.assertEqual(len(quoted), 4, quoted)
        for name in quoted:
            self.assertIn(name.replace("Level N", "Level 2").replace("Stage S", "Stage 1"), world.item_name_to_id)


GROUPS = ("Level Unlocks", "Traps", "Helpers")


class TestItemGroups(unittest.TestCase):
    """Item groups for '!hint', local_items, non_local_items and item links."""

    def setUp(self):
        from ..Items import ITEMS, ITEMS_B, ITEMS_BLOCKS, ITEMS_C, ITEMS_FILLER, ITEMS_TRAPS, ITEMS_USEFUL
        self.wt = AutoWorldRegister.world_types["APFlowFree"]
        self.groups = self.wt.item_name_groups
        self.tables = dict(ITEMS=ITEMS, ITEMS_B=ITEMS_B, ITEMS_C=ITEMS_C, ITEMS_BLOCKS=ITEMS_BLOCKS,
                           ITEMS_FILLER=ITEMS_FILLER, ITEMS_TRAPS=ITEMS_TRAPS, ITEMS_USEFUL=ITEMS_USEFUL)

    def test_groups_hold_real_items(self):
        for g in GROUPS:
            self.assertIn(g, self.groups)
            self.assertTrue(self.groups[g], g)
            self.assertFalse(set(self.groups[g]) - set(self.wt.item_name_to_id), g)

    def test_group_contents(self):
        t = self.tables
        self.assertEqual(set(self.groups["Level Unlocks"]), set(t["ITEMS"]) | set(t["ITEMS_B"]))
        self.assertEqual(set(self.groups["Traps"]), set(t["ITEMS_TRAPS"]))
        self.assertEqual(set(self.groups["Helpers"]), {"Solve Random Pipe", "Skip Puzzle"})
        for name in ("Level 3 Stages", "Level 3 Stages First Half", "Level 1 Stages"):
            self.assertIn(name, self.groups["Level Unlocks"])
        self.assertNotIn("Stage Unlocks", self.groups)   # left out on purpose: data package size

    def test_no_overlap_and_no_filler(self):
        for i, a in enumerate(GROUPS):
            for b in GROUPS[i + 1:]:
                self.assertFalse(set(self.groups[a]) & set(self.groups[b]), (a, b))
        grouped = set().union(*(self.groups[g] for g in GROUPS))
        self.assertNotIn("Flow Bonus", grouped)
        # Every item but filler and the per-stage and block items sits in exactly one group.
        stage_items = (set(self.tables["ITEMS_C"]) - {"Level 1 Stages"}) | set(self.tables["ITEMS_BLOCKS"])
        self.assertFalse(grouped & stage_items)
        self.assertEqual(set(self.wt.item_name_to_id) - grouped, set(self.tables["ITEMS_FILLER"]) | stage_items)

    def test_unlock_groups_are_progression(self):
        cls = self.wt.item_name_to_classification
        self.assertTrue(all(cls[n] == ItemClassification.progression for n in self.groups["Level Unlocks"]))
        self.assertTrue(all(cls[n] == ItemClassification.trap for n in self.groups["Traps"]))
        self.assertTrue(all(cls[n] == ItemClassification.useful for n in self.groups["Helpers"]))

    def test_hint_lookup(self):
        # The lookup MultiServer runs for '!hint <name>': fuzzy match over item and group names from the data
        # package, then the group's items.
        from Utils import get_intended_text
        package = self.wt.get_data_package_data()
        names = set(package["item_name_to_id"]) | set(package["item_name_groups"])
        for typed, group in (("Traps", "Traps"), ("traps", "Traps"), ("Helpers", "Helpers"),
                             ("Level Unlocks", "Level Unlocks")):
            name, usable, _ = get_intended_text(typed, names)
            self.assertTrue(usable, typed)
            self.assertEqual(name, group)
            self.assertEqual(set(package["item_name_groups"][name]), set(self.groups[group]))

    def test_local_items_group_generates(self):
        # Two players keep their traps and helpers at home and their level unlocks away. The groups pass the
        # option check Generate runs, and the fill puts every one of those items where the option says.
        from Fill import distribute_items_restrictive
        from BaseClasses import PlandoOptions
        from worlds.generic.Rules import locality_rules
        opts = {"stage_sanity": 1, "levels": 6, "stages_per_level": 4, "starting_levels": 1,
                "trap_percentage": 50, "solve_random_pipe_count": 2, "skip_puzzle_count": 2,
                "local_items": ["Traps", "Helpers"], "non_local_items": ["Level Unlocks"]}
        mw = setup_multiworld([self.wt, self.wt], steps=(), seed=77, options=opts)
        for p in mw.player_ids:
            o = mw.worlds[p].options
            for opt in (o.local_items, o.non_local_items):
                opt.verify(self.wt, mw.player_name[p], PlandoOptions.bosses)
            self.assertEqual(o.local_items.value, set(self.groups["Traps"]) | set(self.groups["Helpers"]))
        for step in gen_steps:
            call_all(mw, step)
        locality_rules(mw)
        distribute_items_restrictive(mw)
        seen = set()
        for loc in mw.get_locations():
            item = loc.item
            if item is None or item.game != "APFlowFree" or item.code is None:
                continue
            if item.name in self.groups["Traps"] or item.name in self.groups["Helpers"]:
                self.assertEqual(loc.player, item.player, item.name)
                seen.add("local")
            elif item.name in self.groups["Level Unlocks"]:
                self.assertNotEqual(loc.player, item.player, item.name)
                seen.add("non_local")
        self.assertEqual(seen, {"local", "non_local"})
