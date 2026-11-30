from BaseClasses import MultiWorld, ItemClassification
from worlds.generic.Rules import add_item_rule
from .Items import APFlowFreeItem, block_item_name
import re


def _has_all_rule(items, player):
    """Rule: the state holds every one of items. Same as state.has_all(items, player), but it reads the
    item counts with .get, which skips Counter's slow missing-key path on the many items not held yet."""
    if len(items) == 1:
        item = items[0]
        return lambda state: state.prog_items[player].get(item, 0) > 0

    def rule(state):
        held = state.prog_items[player]
        for item in items:
            if not held.get(item, 0):
                return False
        return True
    return rule


def apply_rules(multiworld: MultiWorld, player: int):
    world = multiworld.worlds[player]
    num_levels = world.options.levels.value
    num_stages = world.options.stages_per_level.value
    stage_sanity = world.options.stage_sanity.value
    # Levels 1..starting_levels are free (no unlock item gates them); gating begins at the next level.
    starting_levels = min(world.options.starting_levels.value, num_levels)

    # ---------------------------------------------------------------
    # 1) Access rules — require the matching item before a location
    #    can be checked.  Level 1 is always open (no item gates it).
    # ---------------------------------------------------------------

    # Each location's rule is one "has all of these items" check, built here in full and set once. The
    # sweeps behind the fill and the spoiler playthrough evaluate these rules tens of millions of times
    # on big worlds, so a single call per location (instead of stacked lambdas) matters.
    need = {}
    if stage_sanity == 1:
        # Items: "Level N Stages" (N = 2..num_levels)
        # Locations: "Complete Level N" (N = 1..num_levels)
        for L in range(starting_levels + 1, num_levels + 1):
            need[f"Complete Level {L}"] = [f"Level {L} Stages"]

    elif stage_sanity == 2:
        # Items: "Level N Stages First Half" / "Level N Stages Second Half" (N = 2..num_levels)
        # Locations: "Complete Level N" + "Complete Level N Check 2" (N = 1..num_levels)
        for L in range(starting_levels + 1, num_levels + 1):
            item_first = f"Level {L} Stages First Half"
            item_second = f"Level {L} Stages Second Half"
            need[f"Complete Level {L}"] = [item_first]
            # Check 2 fires only once EVERY stage in the level is done, so it needs both halves.
            need[f"Complete Level {L} Check 2"] = [item_first, item_second]

    elif stage_sanity == 3:
        # Items: "Level N Stage S" (N = 2..num_levels, S = 1..num_stages), or with Stage Unlock Block Size
        # one item per block, "Level N Stages A-B" (a block of one stage keeps "Level N Stage S")
        # Locations: "Level N Stage S Complete" (N = 1..num_levels, S = 1..num_stages)
        for L in range(starting_levels + 1, num_levels + 1):
            for S in range(1, num_stages + 1):
                need[f"Level {L} Stage {S} Complete"] = [world.stage_item_name(L, S)]

    # Variant levels: every location of the level also needs that variant's unlock item(s). On Stage
    # Sanity 1/2 that includes the level-completion checks, since those need the level's stages done.
    for loc_name in world.progression_locations:
        m = re.search(r"Level (\d+)", loc_name)
        names = world.level_variant_items.get(int(m.group(1))) if m else None
        if names:
            need.setdefault(loc_name, []).extend(names)

    for loc_name, items in need.items():
        multiworld.get_location(loc_name, player).access_rule = _has_all_rule(tuple(items), player)

    # Bonus checks: one per variant level (two with a combined variant), sent on the first solved stage
    # of the level, so they need the level open and its variant items. Not part of the goal.
    for loc_name in world.bonus_locations:
        L = int(re.search(r"Level (\d+)", loc_name).group(1))
        if L <= starting_levels:
            opening = ()
        elif stage_sanity == 1:
            opening = (f"Level {L} Stages",)
        elif stage_sanity == 2:
            opening = (f"Level {L} Stages First Half",)
        else:
            opening = tuple(block_item_name(L, a, b) for a, b in world.stage_blocks)
        variant_need = tuple(world.level_variant_items[L])
        multiworld.get_location(loc_name, player).access_rule = (
            lambda state, n=opening, v=variant_need: state.has_all(v, player) and (not n or state.has_any(n, player)))

    # ---------------------------------------------------------------
    # 2) Victory condition — "Complete All Levels" event location
    # ---------------------------------------------------------------
    complete_all_loc = multiworld.get_location("Complete All Levels", player)

    # Build the set of locations that must be reachable to win, based on the goal:
    #   goal 1 = complete everything (all stages/levels)
    #   goal 2 = complete goal_percentage% of the stages in every level. The GOAL is independent of
    #            stage_sanity (stage_sanity only governs how stages/levels unlock), so the client
    #            applies this threshold on every sanity. Only stage_sanity 3 has per-stage locations
    #            to express that threshold here; for stage_sanity 1/2 we require every location
    #            instead — a strict SUPERSET of what the client goals on. That keeps fill safe
    #            (everything the client could need is guaranteed reachable) even though the client
    #            may send CLIENT_GOAL before all of them are checked.
    #   goal 3 = fully complete 80% of the levels.
    # A FIXED canonical subset is chosen (first N stages / first N levels) so the access
    # rule stays monotonic, which AP's fill requires. Thresholds mirror the client's
    # Math.floor(x*pct/100 + 0.5) in goalProgress() so the two agree wherever both can express it.
    goal = world.options.goal.value
    goal_percentage = world.options.goal_percentage.value
    all_locs = [loc for loc in world.progression_locations if loc != "Complete All Levels"]

    def _num_after(label, loc_name):
        m = re.search(label + r" (\d+)", loc_name)
        return int(m.group(1)) if m else None

    if goal == 3:
        lvl_thr = max(1, min(num_levels, int(num_levels * goal_percentage / 100 + 0.5)))
        required = [loc for loc in all_locs if (_num_after("Level", loc) or 0) <= lvl_thr]
    elif goal == 2 and stage_sanity == 3:
        stage_thr = max(1, min(num_stages, int(num_stages * goal_percentage / 100 + 0.5)))
        required = [loc for loc in all_locs if (_num_after("Stage", loc) or 0) <= stage_thr]
    else:
        required = list(all_locs)

    # Every location sits in an always-reachable region, and its access rule is just "has these items"
    # (its level/stage unlock plus the level's variant unlock items). So "can reach every required
    # location" is the same as "has every one of those items", which is far cheaper to evaluate than
    # re-checking thousands of locations on every sweep.
    req_items = set()
    for loc_name in required:
        m = re.match(r"Level (\d+) Stage (\d+) Complete$", loc_name)
        if m:
            lvl = int(m.group(1))
            if lvl > starting_levels:
                req_items.add(world.stage_item_name(lvl, int(m.group(2))))
        else:
            m = re.match(r"Complete Level (\d+)( Check 2)?$", loc_name)
            lvl = int(m.group(1))
            if lvl > starting_levels:
                if stage_sanity == 1:
                    req_items.add(f"Level {lvl} Stages")
                else:
                    req_items.add(f"Level {lvl} Stages First Half")
                    if m.group(2):
                        req_items.add(f"Level {lvl} Stages Second Half")
        req_items.update(world.level_variant_items.get(lvl) or ())
    req_items = tuple(sorted(req_items))
    complete_all_loc.access_rule = lambda state: state.has_all(req_items, player)

    complete_all_loc.place_locked_item(
        APFlowFreeItem("Victory", ItemClassification.progression, None, player)
    )
    multiworld.completion_condition[player] = lambda state: state.has("Victory", player)

    # ---------------------------------------------------------------
    # 3) Self-lock prevention — forbid placing a level's unlock item
    #    at its own completion location (extra safety net).
    # ---------------------------------------------------------------

    def _forbid_item_at_location(item_name: str, location_name: str):
        try:
            loc = multiworld.get_location(location_name, player)
        except KeyError:
            return
        add_item_rule(
            loc,
            lambda it, iname=item_name: not (it.player == player and it.name == iname)
        )

    for loc_name in world.bonus_locations:
        L = int(re.search(r"Level (\d+)", loc_name).group(1))
        if L > starting_levels:
            if stage_sanity == 3:
                for a, b in world.stage_blocks:
                    _forbid_item_at_location(block_item_name(L, a, b), loc_name)
            else:
                _forbid_item_at_location(f"Level {L} Stages" if stage_sanity == 1 else f"Level {L} Stages First Half", loc_name)

    if stage_sanity == 1:
        for L in range(starting_levels + 1, num_levels + 1):
            _forbid_item_at_location(f"Level {L} Stages", f"Complete Level {L}")

    elif stage_sanity == 2:
        for L in range(starting_levels + 1, num_levels + 1):
            _forbid_item_at_location(f"Level {L} Stages First Half", f"Complete Level {L}")
            _forbid_item_at_location(f"Level {L} Stages First Half", f"Complete Level {L} Check 2")
            _forbid_item_at_location(f"Level {L} Stages Second Half", f"Complete Level {L} Check 2")

    elif stage_sanity == 3:
        for L in range(starting_levels + 1, num_levels + 1):
            for S in range(1, num_stages + 1):
                _forbid_item_at_location(world.stage_item_name(L, S), f"Level {L} Stage {S} Complete")
