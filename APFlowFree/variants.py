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
