import random

from worlds.AutoWorld import World
from .Items import ITEMS, ITEMS_B, ITEMS_C, ITEMS_FILLER, ITEMS_TRAPS, ITEMS_USEFUL, ITEMS_VARIANTS, APFlowFreeItem
from .Locations import MAIN_LEVEL_COMPLETION_DICT, SECONDARY_LEVEL_COMPLETION_DICT, INDIVIDUAL_STAGE_COMPLETION_DICT
from .Options import APFlowFreeOptions
from .Rules import apply_rules
from .board_seed_list import BOARD_SEEDS as _BOARD_SEED_LIST
from .stage_seeds import pick_stage_seeds
from .variants import FLAG_ORDER, assign_level_variants, level_items

BOARD_SEEDS = {int(k): v for k, v in _BOARD_SEED_LIST.items()}


class APFlowFreeWorld(World):
    game = "APFlowFree"
    options_dataclass = APFlowFreeOptions
    options: APFlowFreeOptions

    # Create a mapping from item names to their unique IDs
    item_name_to_id = {name: data[0] for name, data in ITEMS.items()}
    item_name_to_id.update({name: data[0] for name, data in ITEMS_B.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_C.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_FILLER.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_TRAPS.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_USEFUL.items()})
    item_name_to_id.update({name: data[0] for name, data in ITEMS_VARIANTS.items()})

    # Use both MAIN_LEVEL_COMPLETION_DICT and SECONDARY_LEVEL_COMPLETION_DICT to create a mapping for locations
    location_name_to_id = {name: data for name, data in MAIN_LEVEL_COMPLETION_DICT.items()}
    location_name_to_id.update({name: data for name, data in SECONDARY_LEVEL_COMPLETION_DICT.items()})
    location_name_to_id.update({name: data for name, data in INDIVIDUAL_STAGE_COMPLETION_DICT.items()})

    # Classification comes from the item tables, so items created by name alone (start inventory,
    # plando, item links) still carry the right classification — a level unlock is always progression.
    item_name_to_classification = {name: data[1] for name, data in ITEMS.items()}
    item_name_to_classification.update({name: data[1] for name, data in ITEMS_B.items()})
    item_name_to_classification.update({name: data[1] for name, data in ITEMS_C.items()})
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

    def generate_early(self):
        # Variant per level. Drawn from its own RNG so the stage seeds (and everything else drawn from
        # self.random) come out exactly as they would without variants.
        o = self.options
        num_levels = o.levels.value
        rng = random.Random(f"APFlowFree variants {self.multiworld.seed} {self.player}")
        self.level_variants = assign_level_variants(
            rng, num_levels, o.min_pairs.value, o.max_pairs.value, o.difficulty_curve.current_key,
            o.puzzle_variants.value, bool(o.combine_variants.value), bool(o.classic_first_level.value))
        # Unlock items each level needs. Those used on free starting levels are given at the start.
        self.level_variant_items = {L: (level_items(v) if o.variant_unlock_items.value else [])
                                    for L, v in self.level_variants.items()}
        start = min(o.starting_levels.value, num_levels)
        self.variant_precollected = {n for L in range(1, start + 1) for n in self.level_variant_items[L]}
        # Room in logic: the level/stage unlocks already pair 1:1 with the checks they open, so every
        # variant item placed in the pool needs a spare check reachable from the start. That leaves
        # (checks on the starting levels - 1) of them; the rest start in the inventory. The ones first
        # needed latest go in the pool.
        per_level = {1: 1, 2: 2}.get(o.stage_sanity.value, o.stages_per_level.value)
        room = max(0, start * per_level - 1)
        first = {}
        for L in range(1, num_levels + 1):
            for n in self.level_variant_items[L]:
                first.setdefault(n, L)
        later = sorted((n for n in first if n not in self.variant_precollected), key=lambda n: (-first[n], ITEMS_VARIANTS[n]))
        self.variant_pool_items = sorted(later[:room], key=ITEMS_VARIANTS.get)
        self.variant_precollected.update(later[room:])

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
                for j in range(1, num_stages + 1):
                    selected_names.append(f"Level {i} Stage {j}")

        # Create the base item pool using the defined stage items.
        itempool = [self.create_item(name) for name in selected_names]

        # Determine how many progression locations were generated in Regions.py.
        progression_count = len(multiworld.worlds[player].progression_locations) - 1

        # Fill the remaining (non-progression) slots. Everything replaces filler 1:1, so the total
        # item count always equals the fillable-location count (no FillError).
        #   1. Useful helper items take their requested counts. If the combined request overflows the
        #      available pool, scale both down proportionally so their RATIO is preserved (e.g. asking
        #      for 10 solve + 15 skip in a 20-slot pool -> 40%/60% -> 8 solve + 12 skip).
        #   2. Traps take a percentage of the filler that REMAINS after useful items.
        #   3. "Flow Bonus" filler takes whatever is left.
        filler_needed = progression_count - len(itempool)
        if filler_needed > 0:
            extras = []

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

            # Variant unlock items take filler slots after the draws above, so the trap picks (and the
            # RNG behind the stage seeds) don't change: plain filler first, then traps, then helpers.
            for name in self.variant_pool_items:
                for kind in (["Flow Bonus"], list(ITEMS_TRAPS), list(ITEMS_USEFUL)):
                    idx = next((i for i in range(len(extras) - 1, -1, -1) if extras[i] in kind), None)
                    if idx is not None:
                        extras[idx] = name
                        break
                else:
                    self.variant_precollected.add(name)   # no free slot left: give it at the start

            for name in extras:
                itempool.append(self.create_item(name))
        else:
            self.variant_precollected.update(self.variant_pool_items)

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
            'seeds': seeds
        }
        # Variants: a table of variant strings plus, per level, an index into it for every stage.
        # Left out entirely when every level is classic, so such slot data matches older versions.
        if any(self.level_variants.values()):
            table = [""] + sorted({v for v in self.level_variants.values() if v},
                                  key=lambda v: [FLAG_ORDER.index(f) for f in v.split("+")])
            slot_data['variant_table'] = table
            slot_data['variants'] = {f"Level {L}": [table.index(v)] * stages_per_level
                                     for L, v in self.level_variants.items()}
            slot_data['variant_items'] = bool(self.options.variant_unlock_items.value)
        return slot_data