# Options

All options go in your `APFlowFree.yaml` under `APFlowFree:`. Names below are the YAML keys. Choice options
take the number shown.

## World size

| Option | Values | Default | Meaning |
| --- | --- | --- | --- |
| `levels` | 1-50 | 10 | Number of levels. |
| `stages_per_level` | 1-100 | 10 | Number of stages (boards) in each level. |
| `starting_levels` | 1-50 | 1 | Levels open from the start with no unlock item. Capped at `levels`. |
| `stage_sanity` | 1, 2, 3 | 1 | How the stages are locked (see below). |
| `stage_unlock_block_size` | 1-10 | 1 | Stage sanity 3 only: how many stages one unlock item opens (see below). |

`stage_sanity` values:

1. One unlock item per level holds all of its stages.
2. Each level is split in two: the first half of the stages and the second half, each with its own item.
3. Every stage has its own item. Large worlds add a lot of items (20 levels of 20 stages with one starting level is 380).

`stage_unlock_block_size` groups the stage sanity 3 items. With 5, one item opens five stages: a level of 12
stages has `Level N Stages 1-5`, `Level N Stages 6-10` and `Level N Stages 11-12`. The last block holds whatever
is left, and a block of one stage uses the usual `Level N Stage S` item. 1 keeps one item per stage. The spots
the blocks free up get filler, or helpers and traps as set below. Big worlds generate much faster with blocks:
50 levels of 100 stages take seconds with blocks of 5, against minutes with one item per stage. It is ignored on
stage sanity 1 and 2.

## Goal

| Option | Values | Default | Meaning |
| --- | --- | --- | --- |
| `goal` | 1, 2, 3 | 1 | 1: complete every level and stage. 2: complete a percentage of the stages in each level. 3: complete a percentage of the levels. |
| `goal_percentage` | 50-100 | 80 | The percentage for goals 2 and 3. Ignored by goal 1. |

## Board size

| Option | Values | Default | Meaning |
| --- | --- | --- | --- |
| `min_pairs` | 2-20 | 3 | Color pairs on the first level's boards. |
| `max_pairs` | 2-20 | 12 | Color pairs on the last level's boards. |
| `difficulty_curve` | linear, gentle, steep | linear | How the size ramps between the two. Gentle stays small longer then grows fast. Steep grows fast then eases off. |

A board is (pairs + 2) cells per side. Large boards are slow to build and the cells get small on screen.
If `min_pairs` is larger than `max_pairs`, the two are swapped.

## Rules

| Option | Values | Default | Meaning |
| --- | --- | --- | --- |
| `strict_mode` | 1 (off), 2 (on) | 1 | When on, a puzzle is not marked complete if any pipe runs parallel to itself. This is a deliberate rule that pushes you to solve it the way it was built. |
| `death_link` | on/off | off | The standard Archipelago DeathLink option. |

## Variants

| Option | Values | Default | Meaning |
| --- | --- | --- | --- |
| `puzzle_variants` | any of Holes, Walls, Rectangular, Hexes, Warps, Bridges | none | Board types to mix in. Each level gets one, dealt evenly. Empty means classic boards only. |
| `combine_variants` | on/off | off | Lets a variant level also get a second, compatible variant. Hexes only combine with Holes, and Bridges only with Rectangular. |
| `classic_first_level` | on/off | on | Keeps level 1 classic. |

Levels with fewer than 5 color pairs always stay classic. A variant level opens with its level and stage unlock
items alone. The old `variant_unlock_items` option is still accepted but does nothing. More in [LOGIC.md](LOGIC.md).

## Helpers and traps

| Option | Values | Default | Meaning |
| --- | --- | --- | --- |
| `solve_random_pipe_count` | 0-50 | 0 | Number of "Solve Random Pipe" items in the pool. |
| `skip_puzzle_count` | 0-20 | 0 | Number of "Skip Puzzle" items in the pool. |
| `trap_percentage` | 0-100 | 0 | Percent of the remaining filler that becomes traps. 0 turns traps off. |

If the two helper counts together exceed the filler available, both are scaled down and keep their ratio.
Traps are brief visual effects only. They never touch your saved progress or the logic.

## Item groups

These names stand for a whole set of items in `local_items`, `non_local_items`, item links and `!hint`:

| Group | Items |
| --- | --- |
| `Level Unlocks` | "Level N Stages" and the "First Half" and "Second Half" items (stage sanity 1 and 2). |
| `Traps` | Every trap. |
| `Helpers` | "Solve Random Pipe" and "Skip Puzzle". |

"Flow Bonus" is in no group. The stage sanity 3 items ("Level N Stage S" and "Level N Stages A-B") have no
group either: there are about 23,500 of them, and a group would add over half a megabyte to the data package.
Archipelago takes only item names in `start_inventory` and `start_inventory_from_pool`, not groups.

```yaml
APFlowFree:
  local_items: ["Traps", "Helpers"]
```
