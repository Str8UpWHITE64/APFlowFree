import random
import unittest

from BaseClasses import ItemClassification
from test.bases import WorldTestBase
from test.general import setup_solo_multiworld
from worlds.AutoWorld import AutoWorldRegister

from .. import BOARD_SEEDS
from ..stage_seeds import pairs_for_level, pick_stage_seeds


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
