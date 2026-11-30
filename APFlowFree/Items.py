from BaseClasses import Item, ItemClassification


MAX_LEVELS = 50
MAX_STAGES = 100

# The original id formula only covers levels and stages up to these. Ids for anything above keep the
# formula off to a separate band, so every id a seed or multiworld already uses stays the same.
LEGACY_LEVELS = 20
LEGACY_STAGES = 20


class APFlowFreeItem(Item):
    game = "APFlowFree"

    @property
    def advancement(self) -> bool:
        # Same answer as Item.advancement, read from a table instead of a flag test: the sweeps behind the
        # fill and the spoiler playthrough ask this millions of times on big worlds.
        try:
            return _ADVANCEMENT[self.classification]
        except KeyError:
            return ItemClassification.progression in self.classification


_ADVANCEMENT = {ItemClassification(v): ItemClassification.progression in ItemClassification(v)
                for v in range(sum(int(c) for c in ItemClassification) + 1)}


def stage_item_id(lvl, stg):
    """Id of 'Level L Stage S' (L >= 2). Levels and stages up to 20 keep their original ids."""
    if lvl <= LEGACY_LEVELS and stg <= LEGACY_STAGES:
        return 10000 + (lvl - 1) * LEGACY_STAGES + stg
    return 1_000_000 + lvl * 1000 + stg


def build_level_items(max_levels=MAX_LEVELS):
    """Mode 1: One item per level — 'Level N Stages'"""
    return {
        f"Level {lvl} Stages": (11000 + lvl, ItemClassification.progression)
        for lvl in range(1, max_levels + 1)
    }


def build_half_items(max_levels=MAX_LEVELS):
    """Mode 2: Two items per level — 'Level N Stages First Half / Second Half'"""
    items = {}
    for lvl in range(1, max_levels + 1):
        base = 12000 + (lvl - 1) * 2
        items[f"Level {lvl} Stages First Half"] = (base, ItemClassification.progression)
        items[f"Level {lvl} Stages Second Half"] = (base + 1, ItemClassification.progression)
    return items


def build_stage_items(max_levels=MAX_LEVELS, max_stages=MAX_STAGES):
    """Mode 3: One item per stage — 'Level 1 Stages' + 'Level N Stage S' for levels 2+"""
    items = {
        "Level 1 Stages": (10000, ItemClassification.progression)
    }
    for lvl in range(2, max_levels + 1):
        for stg in range(1, max_stages + 1):
            item_id = stage_item_id(lvl, stg)
            items[f"Level {lvl} Stage {stg}"] = (item_id, ItemClassification.progression)
    return items


def build_filler_items():
    return {
        "Flow Bonus": (13000, ItemClassification.filler)
    }


def build_trap_items():
    """Traps (id band 14000+). All client-side visual/UX effects; never touch saved progress or logic."""
    return {
        "Board Clear Trap": (14001, ItemClassification.trap),    # clears the in-progress board
        "Fog Trap": (14002, ItemClassification.trap),            # fades the grid + endpoints briefly
        "Color Shuffle Trap": (14003, ItemClassification.trap),  # scrambles the pipe colors briefly
        "Grayscale Trap": (14004, ItemClassification.trap),      # drains all color for ~15s
    }


def build_useful_items():
    """Consumable helpers (id band 15000+). The player banks these and spends them via a button."""
    return {
        "Solve Random Pipe": (15001, ItemClassification.useful),  # solves one random unsolved pipe
        "Skip Puzzle": (15002, ItemClassification.useful),        # instantly completes the current stage
    }


def build_variant_items():
    """Variant unlock items (id band 16000+): stages of a variant need its item."""
    return {
        "Hex Boards": (16001, ItemClassification.progression),
        "Hole Boards": (16002, ItemClassification.progression),
        "Rectangular Boards": (16003, ItemClassification.progression),
        "Wall Boards": (16004, ItemClassification.progression),
        "Warp Boards": (16005, ItemClassification.progression),
        "Bridge Boards": (16006, ItemClassification.progression),
    }


# Pre-build the dicts so they can be imported as module-level constants
ITEMS = build_level_items()
ITEMS_B = build_half_items()
ITEMS_C = build_stage_items()
ITEMS_FILLER = build_filler_items()
ITEMS_TRAPS = build_trap_items()
ITEMS_USEFUL = build_useful_items()
ITEMS_VARIANTS = build_variant_items()
