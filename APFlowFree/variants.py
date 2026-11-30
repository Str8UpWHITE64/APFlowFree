# Board variants per level. Kept free of Archipelago imports so it can be tested on its own.
# The flag strings and their order must match normVariant in index.html.
from .stage_seeds import pairs_for_level

# Option name -> client flag, in the client's canonical order.
VARIANT_FLAGS = {
    "Hexes": "hex",
    "Holes": "holes",
    "Rectangular": "rect",
    "Walls": "walls",
    "Warps": "warps",
    "Bridges": "bridges",
}
FLAG_ORDER = list(VARIANT_FLAGS.values())

# Unlock item for each flag (Variant Unlock Items).
VARIANT_ITEM_NAMES = {
    "hex": "Hex Boards",
    "holes": "Hole Boards",
    "rect": "Rectangular Boards",
    "walls": "Wall Boards",
    "warps": "Warp Boards",
    "bridges": "Bridge Boards",
}

# Boards this small have few layouts and are dealt from the deduped seed list, so they stay classic.
MIN_VARIANT_PAIRS = 5


def compatible(a, b):
    """Whether two flags can share a board (mirrors normVariant: hex takes holes only, bridges rect only)."""
    if a == b:
        return False
    for x, y in ((a, b), (b, a)):
        if x == "hex" and y != "holes":
            return False
        if x == "bridges" and y != "rect":
            return False
    return True


def variant_string(flags):
    return "+".join(f for f in FLAG_ORDER if f in flags)


def assign_level_variants(rng, num_levels, min_pairs, max_pairs, curve, enabled, combine, classic_first):
    """Variant string for each level number ('' = classic).

    One variant per level. Eligible levels (boards of MIN_VARIANT_PAIRS+ pairs, and not Level 1 when
    classic_first) are dealt the enabled variants from a shuffled deck, reshuffled when it runs out,
    so each variant turns up about equally often. With combine, a level may also get one compatible
    extra variant.
    """
    flags = [VARIANT_FLAGS[name] for name in VARIANT_FLAGS if name in enabled]
    out = {level: "" for level in range(1, num_levels + 1)}
    if not flags:
        return out
    lo = min(min_pairs, max_pairs)
    hi = max(min_pairs, max_pairs)
    deck = []
    for level in range(1, num_levels + 1):
        if classic_first and level == 1:
            continue
        if pairs_for_level(level, num_levels, lo, hi, curve) < MIN_VARIANT_PAIRS:
            continue
        if not deck:
            deck = list(flags)
            rng.shuffle(deck)
        chosen = {deck.pop()}
        if combine:
            extra = [f for f in flags if all(compatible(f, c) for c in chosen)]
            if extra and rng.random() < 0.5:
                chosen.add(rng.choice(extra))
        out[level] = variant_string(chosen)
    return out


def level_items(variant):
    """Unlock items a level of this variant needs."""
    return [VARIANT_ITEM_NAMES[f] for f in variant.split("+") if f]


def bonus_names(level, count):
    return [f"Level {level} Bonus"] + [f"Level {level} Bonus {i}" for i in range(2, count + 1)]


def plan_variant_pool(level_items, start, tokens_per_level, bonus_levels, precollected, candidates, rng,
                      start_checks=None, token_name=None):
    """Decide which variant items can sit in the multiworld, and exactly where.

    A step-by-step walk through the fill: each item placed needs a location that is already reachable,
    and each item placed opens more of them. Every non-starting level has `tokens_per_level` unlock
    items (and as many checks); the level's bonus checks (counts in bonus_levels) are sent on the first
    solve, so the first unlock item opens them. A variant level's own checks and its bonus checks all
    need its variant items. Variant items go in bonus checks or in the checks of a starting level
    (start_checks: {level: [location names]}); unlock items take ordinary checks first. With token_name
    (level, n) -> item name, the unlock items that the walk puts in a starting or bonus check are
    pinned there too: those early spots are so few that a random fill sometimes strands the chain. An item is kept only when the walk can still place everything; `candidates` are tried in order.
    The bonus check each kept item sits in is picked with rng from those free at that point in the walk.
    (The world places them there itself: left to the random fill, a chain this tight often dead-ends.)

    tokens_per_level can also be a list: how many checks each of a level's unlock items opens, in order
    (Stage Unlock Block Size). A plain number n means n unlock items that open one check each.

    level_items: {level: [variant item names]}; precollected: names already in the starting inventory.
    Returns (kept names, names that start in the inventory instead, {item name: location name}) for the
    kept variant items and the pinned unlock items.
    """
    levels = sorted(level_items)
    sizes = list(tokens_per_level) if isinstance(tokens_per_level, (list, tuple)) else [1] * tokens_per_level
    per = len(sizes)   # unlock items per level; sizes[i]: checks the (i+1)-th one opens
    opened = [0]   # opened[n]: checks open once a level holds n unlock items
    for size in sizes:
        opened.append(opened[-1] + size)
    full = opened[-1]
    # Levels needing two variant items make the chain much harder for the fill, so keep spare checks then.
    slack = 3 if any(len(v) > 1 for v in level_items.values()) else 1

    levels_of = {}   # variant item -> the levels that need it
    for L in levels:
        for n in level_items[L]:
            levels_of.setdefault(n, []).append(L)

    def walk(pool, pick):
        held = set(precollected) | (set(candidates) - set(pool))   # the ones not kept start in the inventory
        pool_left = set(pool)
        k = {L: 0 for L in levels if L > start}          # unlock items held per level
        tokens_left = sum(per for L in levels if L > start)
        used = set()
        where = {}
        start_checks_ = start_checks or {}

        ok_cache = {}   # level -> whether its variant items are all held; cleared whenever held changes

        def ok(L):
            v = ok_cache.get(L)
            if v is None:
                v = ok_cache[L] = all(n in held for n in level_items[L])
            return v

        def checks(L, o=None):
            return (full if L <= start else opened[k[L]]) if (ok(L) if o is None else o) else 0

        def bonus(L, o=None):
            return bonus_levels.get(L, 0) if (ok(L) if o is None else o) and (L <= start or k[L] >= 1) else 0

        fb_cache = []   # [free bonus names], or empty to recompute; cleared when held, k (0 -> 1) or a used bonus changes

        def free_b_names():
            if not fb_cache:
                fb_cache.append([n for L in levels if bonus(L) for n in bonus_names(L, bonus(L)) if n not in used])
            return fb_cache[0]

        def free_start_names():
            return [n for L in levels if L <= start and ok(L) for n in start_checks_.get(L, []) if n not in used]

        free_c = sum(checks(L) for L in levels)       # ordinary checks reachable and still empty
        while tokens_left or pool_left:
            fb = free_b_names()
            fs = free_start_names()[:max(free_c, 0)]
            best = None   # (gain, kind, key)
            for L in k:
                if k[L] < per:
                    # One more unlock item for L opens its block of checks, and the bonus checks with the first.
                    gain = ((sizes[k[L]], bonus_levels.get(L, 0) if k[L] == 0 else 0)) if ok(L) else (0, 0)
                    if best is None or sum(gain) > sum(best[0]):
                        best = (gain, "token", L)
            if len(fb) + len(fs) >= (slack if len(pool_left) > 1 else 1):
                for n in sorted(pool_left):
                    mine = levels_of.get(n, [])
                    before = [(checks(L), bonus(L)) for L in mine]
                    # The same with n held too, worked out without touching held (and so the ok cache).
                    with_n = [all(x in held or x == n for x in level_items[L]) for L in mine]
                    after = [(checks(L, o), bonus(L, o)) for L, o in zip(mine, with_n)]
                    gain = (sum(a[0] - b[0] for a, b in zip(after, before)),
                            sum(a[1] - b[1] for a, b in zip(after, before)))
                    if best is None or sum(gain) > sum(best[0]):
                        best = (gain, "item", n)
            if best is None or (best[1] == "token" and free_c + len(fb) <= 0):
                return None
            _, kind, key = best
            if kind == "token":
                k[key] += 1
                if k[key] == 1:
                    fb_cache.clear()
                tokens_left -= 1
                slot = None
                if free_c > 0:
                    free_c -= 1
                    if fs:
                        slot = fs[0]   # unlock items take the starting checks first
                elif fb:
                    slot = fb[0]
                if slot is not None:
                    used.add(slot)
                    if slot in fb:
                        fb_cache.clear()
                    if token_name:
                        where[token_name(key, k[key])] = slot   # pinned: the early chain has no room to improvise
            else:
                slot = pick(fs + fb)
                used.add(slot)
                if slot in fs:
                    free_c -= 1
                where[key] = slot
                held.add(key)
                ok_cache.clear()
                fb_cache.clear()
                pool_left.discard(key)
            free_c += best[0][0]   # ordinary checks the step opened
        return where

    kept, rest = [], []
    for name in candidates:
        if walk(kept + [name], lambda choices: choices[-1]) is not None:
            kept.append(name)
        else:
            rest.append(name)
    where = walk(kept, lambda choices: rng.choice(choices)) if kept else {}
    return kept, rest, where
