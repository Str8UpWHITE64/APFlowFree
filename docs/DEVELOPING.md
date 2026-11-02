# Developing

The repository has two parts: the apworld in `APFlowFree/` and the browser client `index.html`, a single file
with no build step. Open it in a browser to try a change.

## Same seed, same board

A seed must always build the exact same board, or games in progress would change under players. The apworld
picks seeds and the client builds the boards, so two checks guard that. They need Node.js.

### `node tools/check_generator.js`

Runs the puzzle generator from `index.html` over a fixed set of boards (every size, the seed formats the apworld
and client use, the tryout boards and each variant) and compares fingerprints stored in
`tools/generator_fingerprints.json`. A fingerprint covers the board, its solution and how many random numbers
were drawn. Any difference fails the check.

Run `node tools/check_generator.js --update` only for a deliberate breaking change to the generator.

### `node tools/check_board_seeds.js`

Keeps `APFlowFree/board_seed_list.py` in sync with the generator. Small boards have few distinct layouts, so the
apworld deals their seeds from that list. The check confirms that:

- each listed seed still builds a board with that many pairs,
- no two listed seeds build the same board (up to rotation, mirroring and color swaps),
- the pairs-per-level formula in `APFlowFree/stage_seeds.py` matches `getPairsForLevel` in `index.html`.

Run `node tools/check_board_seeds.js --build` only after a deliberate generator change.

## Tests

The world tests are in `APFlowFree/test/`. Copy the `APFlowFree` folder into the `worlds` folder of an
Archipelago source checkout and run them from there with `pytest worlds/APFlowFree/test`.

## Building the .apworld

An `.apworld` is a zip of the world folder. Zip the `APFlowFree` folder so that the folder itself is at the top
of the archive, then rename the file to `APFlowFree.apworld`.

The folder name must stay `APFlowFree`. `APFlowFree/archipelago.json` holds the version and the minimum
Archipelago version (0.6.0).
