import random
import re
import unittest

from BaseClasses import ItemClassification
from test.bases import WorldTestBase
from test.general import setup_multiworld, setup_solo_multiworld
from worlds.AutoWorld import AutoWorldRegister

from .. import BOARD_SEEDS
from ..stage_seeds import pairs_for_level, pick_stage_seeds
from ..variants import MIN_VARIANT_PAIRS, assign_level_variants, compatible


class FlowTestBase(WorldTestBase):
    game = "APFlowFree"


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

    def test_variant_item_band(self):
        ids = self.world.item_name_to_id
        band = {ids[n] for n in ("Hex Boards", "Hole Boards", "Rectangular Boards", "Wall Boards",
                                 "Warp Boards", "Bridge Boards")}
        self.assertEqual(band, set(range(16001, 16007)))
        others = {v for k, v in ids.items() if not k.endswith(" Boards")}
        self.assertFalse(band & others)
        # Everything outside the stage bands (1_000_000+ and 2_000_000+) stays below them.
        stage_item = re.compile(r"Level \d+ Stage \d+$")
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
        # stage-sanity table), 100 half items, 1 filler, 4 traps, 2 helpers, 6 variants
        self.assertEqual(len(items), 49 * 100 + 50 + 100 + 1 + 4 + 2 + 6)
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


class TestVariantItemRules(FlowTestBase):
    # Two classic starting levels leave room for one variant item in the pool.
    options = {"stage_sanity": 1, "levels": 6, "stages_per_level": 3, "min_pairs": 3, "max_pairs": 8,
               "puzzle_variants": ["Hexes"], "starting_levels": 2}

    def test_level_needs_its_variant_item(self):
        loc = "Complete Level 3"
        self.collect_by_name("Level 3 Stages")
        self.assertFalse(self.can_reach_location(loc), "variant level reachable without its item")
        self.collect_by_name("Hex Boards")
        self.assertTrue(self.can_reach_location(loc))

    def test_item_in_pool(self):
        self.assertIn("Hex Boards", [i.name for i in self.multiworld.itempool if i.player == self.player])

    def test_slot_data(self):
        sd = self.world.fill_slot_data()
        self.assertEqual(sd["variant_table"], ["", "hex"])
        self.assertEqual(sd["variants"]["Level 2"], [0, 0, 0])
        self.assertEqual(sd["variants"]["Level 3"], [1, 1, 1])
        self.assertTrue(sd["variant_items"])


class TestVariantItemOnStartingLevel(FlowTestBase):
    options = {"stage_sanity": 1, "levels": 5, "stages_per_level": 3, "min_pairs": 5, "max_pairs": 8,
               "puzzle_variants": ["Hexes"], "classic_first_level": False, "starting_levels": 1}

    def test_given_at_start(self):
        start = [i.name for i in self.multiworld.precollected_items[self.player]]
        self.assertIn("Hex Boards", start)
        self.assertNotIn("Hex Boards", [i.name for i in self.multiworld.itempool if i.player == self.player])


class TestVariantItemsSanity2(FlowTestBase):
    options = {"stage_sanity": 2, "levels": 5, "stages_per_level": 4, "min_pairs": 6, "max_pairs": 9,
               "puzzle_variants": ["Bridges"], "starting_levels": 1}

    def test_room_for_one_item(self):
        # Level 1 is classic and gives two checks: room for one item, and Bridges takes it.
        self.assertIn("Bridge Boards", [i.name for i in self.multiworld.itempool if i.player == self.player])

    def test_level_checks_need_item(self):
        self.collect_by_name(["Level 3 Stages First Half", "Level 3 Stages Second Half"])
        for loc in ("Complete Level 3", "Complete Level 3 Check 2"):
            self.assertFalse(self.can_reach_location(loc), loc)
        self.collect_by_name("Bridge Boards")
        for loc in ("Complete Level 3", "Complete Level 3 Check 2"):
            self.assertTrue(self.can_reach_location(loc), loc)


class TestVariantItemsSanity3(FlowTestBase):
    options = {"stage_sanity": 3, "levels": 4, "stages_per_level": 3, "min_pairs": 6, "max_pairs": 9,
               "puzzle_variants": ["Warps"], "starting_levels": 1}

    def test_stage_needs_item(self):
        loc = "Level 2 Stage 2 Complete"
        self.collect_by_name("Level 2 Stage 2")
        self.assertFalse(self.can_reach_location(loc))
        self.collect_by_name("Warp Boards")
        self.assertTrue(self.can_reach_location(loc))


class TestVariantsWithoutItems(FlowTestBase):
    options = {"levels": 6, "stages_per_level": 3, "min_pairs": 5, "max_pairs": 9,
               "puzzle_variants": ALL_VARIANTS, "variant_unlock_items": False}

    def test_no_variant_items(self):
        pool = [i.name for i in self.multiworld.itempool if i.player == self.player]
        self.assertFalse([n for n in pool if n.endswith(" Boards")])
        self.assertFalse(self.world.fill_slot_data()["variant_items"])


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
# Tight pools: so few locations that variant items may have to start in the inventory.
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
