from typing import Dict
from BaseClasses import Location
from .Items import MAX_LEVELS, MAX_STAGES, LEGACY_LEVELS, LEGACY_STAGES


class APFlowFreeLocation(Location):
    game = "APFlowFree"

    # Every location sits in "Levels", which Menu opens with no rule, so the region is always reachable
    # and only the access rule decides. The fill and the spoiler playthrough call can_reach tens of
    # millions of times on big worlds, so setting a rule also makes it this location's can_reach: the
    # sweeps then call the rule itself, with no region lookup and no wrapper call in between.

    def can_reach(self, state) -> bool:
        return self.access_rule(state)

    @property
    def access_rule(self):
        return self.__dict__.get("_access_rule", Location.access_rule)

    @access_rule.setter
    def access_rule(self, rule):
        self._access_rule = rule
        self.can_reach = rule


def stage_location_id(lvl, stg):
    """Id of 'Level L Stage S Complete'. Levels and stages up to 20 keep their original ids."""
    if lvl <= LEGACY_LEVELS and stg <= LEGACY_STAGES:
        return 100000 + (lvl - 1) * LEGACY_STAGES + (stg - 1)
    return 2_000_000 + lvl * 1000 + stg


def build_main_locations(max_levels=MAX_LEVELS):
    """Mode 1: One location per level — 'Complete Level N'.
    ('Complete All Levels' is an addressless victory event created in Regions.py, so it has no id.)"""
    return {f"Complete Level {lvl}": 110000 + lvl for lvl in range(1, max_levels + 1)}


def build_secondary_locations(max_levels=MAX_LEVELS):
    """Mode 2 extra checks: 'Complete Level N Check 2'"""
    return {
        f"Complete Level {lvl} Check 2": 111000 + lvl
        for lvl in range(1, max_levels + 1)
    }


def build_individual_locations(max_levels=MAX_LEVELS, max_stages=MAX_STAGES):
    """Mode 3: One location per stage — 'Level N Stage S Complete'"""
    locs = {}
    for lvl in range(1, max_levels + 1):
        for stg in range(1, max_stages + 1):
            loc_id = stage_location_id(lvl, stg)
            locs[f"Level {lvl} Stage {stg} Complete"] = loc_id
    return locs


def build_bonus_locations(max_levels=MAX_LEVELS):
    """One 'Level N Bonus' check per variant level (own band, clear of every other id)."""
    locs = {f"Level {lvl} Bonus": 3_000_000 + lvl for lvl in range(1, max_levels + 1)}
    for lvl in range(1, max_levels + 1):   # a level with two variants (Combine Variants) gets a second
        locs[f"Level {lvl} Bonus 2"] = 3_001_000 + lvl
    return locs


# Pre-build the dicts so they can be imported as module-level constants
MAIN_LEVEL_COMPLETION_DICT: Dict[str, int] = build_main_locations()
SECONDARY_LEVEL_COMPLETION_DICT: Dict[str, int] = build_secondary_locations()
INDIVIDUAL_STAGE_COMPLETION_DICT: Dict[str, int] = build_individual_locations()
BONUS_LOCATION_DICT: Dict[str, int] = build_bonus_locations()
