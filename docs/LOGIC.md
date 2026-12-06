# Items, locations and logic

## Levels and stages

The game has `levels` levels, each with `stages_per_level` boards. Solving a board sends a check.
The first `starting_levels` levels are open from the start. Every other level needs unlock items.

## StageSanity

`stage_sanity` decides what the unlock items and checks look like.

| Value | Unlock items (from level `starting_levels + 1`) | Locations |
| --- | --- | --- |
| 1 | `Level N Stages` | `Complete Level N` |
| 2 | `Level N Stages First Half` and `Level N Stages Second Half` | `Complete Level N` and `Complete Level N Check 2` |
| 3 | `Level N Stage S` for every stage | `Level N Stage S Complete` |

With value 3 and `stage_unlock_block_size` above 1, the unlock items cover blocks of stages instead:
`Level N Stages A-B` opens stages A to B, and each `Level N Stage S Complete` in the block needs it. The blocks
start at stage 1 and the last one holds whatever is left (`Level N Stages 96-98` for 98 stages in blocks of 5).
A last block of one stage uses `Level N Stage S`.

With value 2, `Complete Level N` needs the first half. `Complete Level N Check 2` is sent once every stage in
the level is done, so it needs both halves.

An unlock item is never placed at a check it opens (with blocks, any check of its block).

## Variants

With `puzzle_variants` set, each eligible level is given one variant (two with `combine_variants`), dealt from a
shuffled deck so each turns up about equally often. Level 1 stays classic with `classic_first_level`, and
levels with fewer than 5 color pairs stay classic.

With `variant_unlock_items` on, each variant has an item, and a variant level's checks also need it:

| Variant | Item |
| --- | --- |
| Hexes | `Hex Boards` |
| Holes | `Hole Boards` |
| Rectangular | `Rectangular Boards` |
| Walls | `Wall Boards` |
| Warps | `Warp Boards` |
| Bridges | `Bridge Boards` |

Items for variants on starting levels are given at the start. All six are in the item group `Variant Boards`.

## Bonus checks

Every variant level gets a `Level N Bonus` check, sent on the first stage solved in that level. A level with two
variants also gets `Level N Bonus 2`. They give the variant items somewhere to go. They need the level to be
open and its variant items, and they are not part of the goal. They are only added when `variant_unlock_items`
is on.

## Other items

- `Flow Bonus`: plain filler.
- `Solve Random Pipe`: a helper you spend in the client to solve one random unsolved pipe on the current board.
- `Skip Puzzle`: a helper you spend to complete the stage you are on, which sends its check.
- Traps: `Board Clear Trap`, `Fog Trap`, `Color Shuffle Trap`, `Grayscale Trap`. Short visual effects only.

## Goal

The goal is the event `Complete All Levels`.

- Goal 1 needs every level and stage.
- Goal 2 needs `goal_percentage` percent of the stages in every level.
- Goal 3 needs `goal_percentage` percent of the levels fully complete. Any levels count in the client; the
  generator checks it with the first levels, from level 1 upward.

The client decides when the goal is met from your progress, whatever `stage_sanity` is. For `stage_sanity` 1 and 2
the generator requires every check to be reachable, which is stricter than the client's goal, so a seed is never
unbeatable.

## IDs

Ids for levels and stages up to 20 are fixed so existing seeds keep working. Larger levels and stages, bonus
checks and variant items use their own id ranges. The block items `Level N Stages A-B` are
`4_000_000 + N * 100_000 + A * 1000 + B`.
