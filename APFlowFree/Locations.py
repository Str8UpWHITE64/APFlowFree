from typing import Dict
from BaseClasses import Location
from .Items import MAX_LEVELS, MAX_STAGES, LEGACY_LEVELS, LEGACY_STAGES


class APFlowFreeLocation(Location):
    game = "APFlowFree"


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


# Pre-build the dicts so they can be imported as module-level constants
MAIN_LEVEL_COMPLETION_DICT: Dict[str, int] = build_main_locations()
SECONDARY_LEVEL_COMPLETION_DICT: Dict[str, int] = build_secondary_locations()
INDIVIDUAL_STAGE_COMPLETION_DICT: Dict[str, int] = build_individual_locations()
