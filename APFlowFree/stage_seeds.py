# Stage seed selection. Kept free of Archipelago imports so tools/check_board_seeds.js can run
# pairs_for_level directly and compare it with the client.
import math


def pairs_for_level(level, num_levels, min_pairs, max_pairs, curve):
    """Color pairs on a level's boards. Mirrors getPairsForLevel in index.html exactly."""
    lo = max(2, min_pairs)
    hi = max(lo, max_pairs)
    t = (max(1, level) - 1) / (num_levels - 1) if num_levels > 1 else 0
    if curve == "gentle":
        t = t * t
    elif curve == "steep":
        t = math.sqrt(t)
    p = math.floor(lo + (hi - lo) * t + 0.5)  # JS Math.round
    return max(2, min(20, max(lo, min(hi, p))))


def pick_stage_seeds(rng, num_levels, stages_per_level, min_pairs, max_pairs, curve, board_seeds):
    """Seeds for every stage, keyed by level name.

    Sizes listed in board_seeds (small boards with few possible layouts) are dealt from a shuffled
    deck of seeds that each build a different board, shared across every level of that size, so
    nothing repeats until the deck runs out. Then it's reshuffled. Other sizes get random seeds.
    """
    decks = {}

    def draw(pairs):
        deck = decks.get(pairs)
        if not deck:
            deck = list(board_seeds[pairs])
            rng.shuffle(deck)
            decks[pairs] = deck
        return deck.pop()

    seeds = {}
    for level in range(1, num_levels + 1):
        pairs = pairs_for_level(level, num_levels, min_pairs, max_pairs, curve)
        if pairs in board_seeds:
            seeds[f"Level {level}"] = [draw(pairs) for _ in range(stages_per_level)]
        else:
            seeds[f"Level {level}"] = [rng.randint(100000000, 999999999) for _ in range(stages_per_level)]
    return seeds
