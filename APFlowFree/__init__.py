import random

from worlds.AutoWorld import World
from .Items import ITEMS, ITEMS_B, ITEMS_C, ITEMS_BLOCKS, ITEMS_FILLER, ITEMS_TRAPS, ITEMS_USEFUL, ITEMS_VARIANTS, APFlowFreeItem, block_item_name, stage_blocks
from .Locations import MAIN_LEVEL_COMPLETION_DICT, SECONDARY_LEVEL_COMPLETION_DICT, INDIVIDUAL_STAGE_COMPLETION_DICT, BONUS_LOCATION_DICT
from .Options import APFlowFreeOptions
from .Rules import apply_rules
from .board_seed_list import BOARD_SEEDS as _BOARD_SEED_LIST
from .stage_seeds import pick_stage_seeds
from .variants import FLAG_ORDER, assign_level_variants, level_items, plan_variant_pool

BOARD_SEEDS = {int(k): v for k, v in _BOARD_SEED_LIST.items()}


class APFlowFreeWorld(World):
    game = "APFlowFree"
    options_dataclass = APFlowFreeOptions
    options: APFlowFreeOptions

    # Create a mapping from item names to their unique IDs
    item_name_to_id = {name: data[0] for name, data in ITEMS.items()}
    item_name_to_id.update({name: data[0] for name, data in ITEMS_B.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_C.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_BLOCKS.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_FILLER.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_TRAPS.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_USEFUL.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_VARIANTS.items()})

    # Use both MAIN_LEVEL_COMPLETION_DICT and SECONDARY_LEVEL_COMPLETION_DICT to create a mapping for locations
    location_name_to_id = {name: data for name, data in MAIN_LEVEL_COMPLETION_DICT.items()}
    location_name_to_id.update({name: data for name, data in SECONDARY_LEVEL_COMPLETION_DICT.items()})
    location_name_to_id.update({name: data for name, data in INDIVIDUAL_STAGE_COMPLETION_DICT.items()})
    location_name_to_id.update(BONUS_LOCATION_DICT)

    # Classification comes from the item tables, so items created by name alone (start inventory,
    # plando, item links) still carry the right classification — a level unlock is always progression.
    item_name_to_classification = {name: data[1] for name, data in ITEMS.items()}
    item_name_to_classification.update({name: data[1] for name, data in ITEMS_B.items()})
    item_name_to_classification.update({name: data[1] for name, data in ITEMS_C.items()})
    item_name_to_classification.update({name: data[1] for name, data in ITEMS_BLOCKS.items()})
    item_name_to_classification.update({name: data[1] for name, data in ITEMS_FILLER.items()})
    item_name_to_classification.update({name: data[1] for name, data in ITEMS_TRAPS.items()})
    item_name_to_classification.update({name: data[1] for name, data in ITEMS_USEFUL.items()})
    item_name_to_classification.update({name: data[1] for name, data in ITEMS_VARIANTS.items()})

    item_name_groups = {"Variant Boards": set(ITEMS_VARIANTS)}

    def create_item(self, name: str) -> APFlowFreeItem:
        """
        Create an instance of an APFlowFreeItem.
        """
        if name not in self.item_name_to_id:
            raise ValueError(f"Item '{name}' not found in ITEMS!")
        return APFlowFreeItem(name, self.item_name_to_classification[name], self.item_name_to_id[name], self.player)

    @staticmethod
    def interpret_slot_data(slot_data: dict) -> dict:
        # Universal Tracker hands this back as multiworld.re_gen_passthrough["APFlowFree"] when it rebuilds
        # the world, so generate_early can reproduce the real seed's variants.
        return slot_data

    def _apply_slot_data(self, slot):
        o = self.options
        o.levels.value = slot["number_of_levels"]
        o.stages_per_level.value = slot["stages_per_level"]
        o.stage_sanity.value = slot["stage_sanity"]
        # Left out of the slot data at the default (1), like older versions.
        o.stage_unlock_block_size.value = slot.get("stage_unlock_block_size", 1)
        o.starting_levels.value = slot["starting_levels"]
        o.goal.value = slot["goal"]
        o.goal_percentage.value = slot["goal_percentage"]
        # Slot data leaves the variant keys out when every level is classic, so such seeds have no unlock items.
        o.variant_unlock_items.value = int(bool(slot.get("variant_items", False)))
        table = slot.get("variant_table", [""])
        self.level_variants = {L: "" for L in range(1, o.levels.value + 1)}
        for name, indexes in slot.get("variants", {}).items():
            if indexes:
                self.level_variants[int(name.split()[-1])] = table[indexes[0]]

    def generate_early(self):
        # Variant per level. Drawn from its own RNG so the stage seeds (and everything else drawn from
        # self.random) come out exactly as they would without variants.
        o = self.options
        slot = getattr(self.multiworld, "re_gen_passthrough", {}).get(self.game)
        if slot:
            # Universal Tracker rebuild: the multiworld seed differs from the real one, so the variants
            # (and the options a YAML can't pin down) come from the slot data instead of being rolled again.
            self._apply_slot_data(slot)
        else:
            rng = random.Random(f"APFlowFree variants {self.multiworld.seed} {self.player}")
            self.level_variants = assign_level_variants(
                rng, o.levels.value, o.min_pairs.value, o.max_pairs.value, o.difficulty_curve.current_key,
                o.puzzle_variants.value, bool(o.combine_variants.value), bool(o.classic_first_level.value))
        num_levels = o.levels.value
        # Stage Sanity 3 unlock blocks: (first, last) stage of each, the same for every level. Block size 1
        # (and Stage Sanity 1/2) gives one block per stage.
        self.block_size = o.stage_unlock_block_size.value if o.stage_sanity.value == 3 else 1
        self.stage_blocks = stage_blocks(o.stages_per_level.value, self.block_size)
        self.stage_block_of = {S: (a, b) for a, b in self.stage_blocks for S in range(a, b + 1)}
        # Unlock items each level needs. Those used on free starting levels are given at the start.
        self.level_variant_items = {L: (level_items(v) if o.variant_unlock_items.value else [])
                                    for L, v in self.level_variants.items()}
        start = min(o.starting_levels.value, num_levels)
        self.variant_precollected = {n for L in range(1, start + 1) for n in self.level_variant_items[L]}
        # A "Level N Bonus" check for every variant level (two for a level with two variants), sent on
        # the first solve in the level, so the variant items always have somewhere to go.
        self.bonus_levels = {L: len(names) for L, names in self.level_variant_items.items() if names}
        # Which variant items fit in the multiworld: plan_variant_pool walks the fill to check each has a
        # reachable bonus check to sit in, and picks that check. The ones first needed latest are tried
        # first; any that don't fit start in the inventory. Own RNG again, so seeds are untouched.
        # Unlock items per level; with unlock blocks, the number of checks each one opens instead.
        per_level = {1: 1, 2: 2}.get(o.stage_sanity.value, o.stages_per_level.value)
        if self.block_size > 1:
            per_level = [b - a + 1 for a, b in self.stage_blocks]
        first = {}
        for L in range(1, num_levels + 1):
            for n in self.level_variant_items[L]:
                first.setdefault(n, L)
        later = sorted((n for n in first if n not in self.variant_precollected), key=lambda n: (-first[n], ITEMS_VARIANTS[n]))
        sanity = o.stage_sanity.value
        token_name = (lambda L, i: f"Level {L} Stages") if sanity == 1 else (
            (lambda L, i: f"Level {L} Stages {'First' if i == 1 else 'Second'} Half") if sanity == 2 else
            (lambda L, i: block_item_name(L, *self.stage_blocks[i - 1])))
        stages = o.stages_per_level.value
        start_checks = {L: ([f"Complete Level {L}"] if sanity == 1 else
                            [f"Complete Level {L}", f"Complete Level {L} Check 2"] if sanity == 2 else
                            [f"Level {L} Stage {S} Complete" for S in range(1, stages + 1)])
                        for L in range(1, start + 1)}
        pool, rest, all_locks = plan_variant_pool(
            self.level_variant_items, start, per_level, self.bonus_levels, self.variant_precollected, later,
            random.Random(f"APFlowFree variant bonus {self.multiworld.seed} {self.player}"), start_checks,
            token_name)
        self.variant_pool_items = sorted(pool, key=ITEMS_VARIANTS.get)
        self.variant_locks = {n: loc for n, loc in all_locks.items() if n in ITEMS_VARIANTS}
        self.pinned_tokens = {n: loc for n, loc in all_locks.items() if n not in ITEMS_VARIANTS}
        self.variant_precollected.update(rest)

    # Same as World.collect / World.remove, written out in one call: the fill collects the whole remaining
    # pool for every item it places, so these run millions of times on big worlds.
    def collect(self, state, item) -> bool:
        if item.advancement:
            state.prog_items[self.player][item.name] += 1
            return True
        return False

    def remove(self, state, item) -> bool:
        if item.advancement:
            held = state.prog_items[self.player]
            held[item.name] -= 1
            if held[item.name] < 1:
                del held[item.name]
            return True
        return False

    def stage_item_name(self, lvl, stg):
        """Stage Sanity 3: the unlock item that opens stage stg of level lvl (its block's item)."""
        return block_item_name(lvl, *self.stage_block_of[stg])

    def get_filler_item_name(self) -> str:
        # Used by item links / plando to pad the pool; the default could pick a level unlock.
        return "Flow Bonus"

    def create_items(self):
        selected_names = []

        # Build the item pool for the multiworld based on the player's selected number of levels.
        multiworld = self.multiworld
        player = self.player

        # Retrieve the number of levels, stages, and stage sanity setting from the player's options.
        num_levels = self.options.levels.value
        num_stages = self.options.stages_per_level.value
        stage_sanity = self.options.stage_sanity.value
        # Levels 1..start are free (no unlock item); unlock items begin at start+1.
        start = min(self.options.starting_levels.value, num_levels)

        if stage_sanity == 1:
            # Build a list of stage item names for the selected levels.
            selected_names = [f"Level {i} Stages" for i in range(start + 1, num_levels + 1)]

        elif stage_sanity == 2:
            for i in range(start + 1, num_levels + 1):
                selected_names.append(f"Level {i} Stages First Half")
                selected_names.append(f"Level {i} Stages Second Half")

        elif stage_sanity == 3:
            for i in range(start + 1, num_levels + 1):
                for a, b in self.stage_blocks:
                    selected_names.append(block_item_name(i, a, b))

        # Create the base item pool using the defined stage items.
        itempool = [self.create_item(name) for name in selected_names if name not in self.pinned_tokens]

        # Determine how many progression locations were generated in Regions.py.
        progression_count = len(multiworld.worlds[player].progression_locations) - 1
        pinned = len(self.pinned_tokens)   # unlock items already placed in a check; they still count below

        # Fill the remaining (non-progression) slots. Everything replaces filler 1:1, so the total
        # item count always equals the fillable-location count (no FillError).
        #   1. Useful helper items take their requested counts. If the combined request overflows the
        #      available pool, scale both down proportionally so their RATIO is preserved (e.g. asking
        #      for 10 solve + 15 skip in a 20-slot pool -> 40%/60% -> 8 solve + 12 skip).
        #   2. Traps take a percentage of the filler that REMAINS after useful items.
        #   3. "Flow Bonus" filler takes whatever is left.
        filler_needed = progression_count - len(itempool) - pinned
        n_bonus = len(self.bonus_locations)
        if filler_needed > 0 or n_bonus:
            extras = []
            filler_needed = max(filler_needed, 0)

            req_solve = self.options.solve_random_pipe_count.value
            req_skip = self.options.skip_puzzle_count.value
            req_useful = req_solve + req_skip
            if req_useful <= filler_needed:
                n_solve, n_skip = req_solve, req_skip
            else:
                # Overflow: distribute the whole pool by the requested ratio (skip gets the remainder
                # so the two always sum to exactly filler_needed).
                n_solve = round(filler_needed * req_solve / req_useful)
                n_skip = filler_needed - n_solve
            extras += ["Solve Random Pipe"] * n_solve
            extras += ["Skip Puzzle"] * n_skip

            remaining = filler_needed - n_solve - n_skip
            trap_pct = self.options.trap_percentage.value
            num_traps = min(round(remaining * trap_pct / 100), remaining)
            trap_names = list(ITEMS_TRAPS.keys())
            for _ in range(num_traps):
                extras.append(self.random.choice(trap_names))

            extras += ["Flow Bonus"] * (remaining - num_traps)
            # The bonus checks add plain filler on top, after every draw above, so the trap picks (and
            # the stage seeds behind them) match a world without bonus checks.
            extras += ["Flow Bonus"] * max(0, n_bonus - len(self.variant_locks))
            # Items locked into ordinary checks (beyond the bonus checks) use up filler slots instead.
            excess = max(0, len(self.variant_locks) - n_bonus)
            if excess:
                del extras[len(extras) - excess:]

            for name in extras:
                itempool.append(self.create_item(name))

        # Variant unlock items (and the few unlock items pinned in the early checks) sit where the planner chose.
        for name, loc in sorted(self.pinned_tokens.items()):
            multiworld.get_location(loc, player).place_locked_item(self.create_item(name))
        for name, loc in sorted(self.variant_locks.items(), key=lambda kv: ITEMS_VARIANTS[kv[0]]):
            multiworld.get_location(loc, player).place_locked_item(self.create_item(name))

        for name in sorted(self.variant_precollected, key=ITEMS_VARIANTS.get):
            multiworld.push_precollected(self.create_item(name))

        # Add the completed pool to the multiworld itempool.
        multiworld.itempool += itempool

    def create_regions(self):

        from .Regions import create_apflowfree_regions
        create_apflowfree_regions(self.multiworld, self.player)

    def set_rules(self):
        apply_rules(self.multiworld, self.player)

    def fill_slot_data(self):
        player = self.player

        # Retrieve option values from the multiworld options.
        num_levels = self.options.levels.value
        stages_per_level = self.options.stages_per_level.value
        stage_sanity = self.options.stage_sanity.value
        strict_mode = self.options.strict_mode.value
        goal = self.options.goal.value
        goal_percentage = self.options.goal_percentage.value

        # Board-size knobs (color pairs per board + ramp shape). Clamp so min <= max.
        min_pairs = min(self.options.min_pairs.value, self.options.max_pairs.value)
        max_pairs = max(self.options.min_pairs.value, self.options.max_pairs.value)
        difficulty_curve = self.options.difficulty_curve.current_key

        # How many levels are unlocked from the start (clamped to the number of levels).
        starting_levels = min(self.options.starting_levels.value, num_levels)

        # A seed for each stage within each level. Uses the world's seeded RNG so the same multiworld
        # seed always produces the same puzzles. Small boards come from a deck of known-distinct boards.
        seeds = pick_stage_seeds(self.random, num_levels, stages_per_level, min_pairs, max_pairs,
                                 difficulty_curve, BOARD_SEEDS)

        # Format the slot data in the expected structure.
        slot_data = {
            'player': player,
            'goal': goal,
            'goal_percentage': goal_percentage,
            'number_of_levels': num_levels,
            'stages_per_level': stages_per_level,
            'stage_sanity': stage_sanity,
            'strict_mode': strict_mode,
            'starting_levels': starting_levels,
            'min_pairs': min_pairs,
            'max_pairs': max_pairs,
            'difficulty_curve': difficulty_curve,
            'death_link': bool(self.options.death_link.value),
            'world_version': self.world_version.as_simple_string(),
            'seeds': seeds
        }
        # Stage Sanity 3 unlock blocks. Left out at the default (1), so such slot data matches older versions.
        if self.block_size > 1:
            slot_data['stage_unlock_block_size'] = self.block_size
        # Variants: a table of variant strings plus, per level, an index into it for every stage.
        # Left out entirely when every level is classic, so such slot data matches older versions.
        if any(self.level_variants.values()):
            table = [""] + sorted({v for v in self.level_variants.values() if v},
                                  key=lambda v: [FLAG_ORDER.index(f) for f in v.split("+")])
            slot_data['variant_table'] = table
            slot_data['variants'] = {f"Level {L}": [table.index(v)] * stages_per_level
                                     for L, v in self.level_variants.items()}
            slot_data['variant_items'] = bool(self.options.variant_unlock_items.value)
            if self.bonus_levels:
                slot_data['bonus_levels'] = {str(L): n for L, n in sorted(self.bonus_levels.items())}
        return slot_data