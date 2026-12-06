# APFlowFree

An [Archipelago](https://archipelago.gg) randomizer for Flow Free style puzzles. You connect the browser client,
solve boards to send checks, and receive the items that unlock more levels and stages.

## What you need

There is no public release yet, so you play from a copy of this repository (clone it or download it as a zip).

- Archipelago 0.6.0 or newer (tested on 0.7.0), to generate and host the game
- The `APFlowFree` folder and `index.html` from this repository
- A modern web browser (desktop or phone)

## Install

1. Zip the `APFlowFree` folder so the folder itself is at the top of the archive, and rename the file to
   `APFlowFree.apworld` (see [docs/DEVELOPING.md](docs/DEVELOPING.md)).
2. Put `APFlowFree.apworld` in the `custom_worlds` folder of your Archipelago install.
3. Restart the Archipelago Launcher so it loads the world.
4. Open `index.html` from your copy of the repository in a browser. It is a single file and needs no server.

Players who only connect to someone else's game need just `index.html`.

## Play

1. **Generate.** In the Archipelago Launcher, choose "Generate Template Options" and edit the `APFlowFree.yaml`
   it creates. Set `name: Player1`, then pick your options. Every option is explained in
   [docs/OPTIONS.md](docs/OPTIONS.md). The three that change the game most:
   - `levels` and `stages_per_level`: how big the game is.
   - `stage_sanity`: how many unlock items the stages are split into.
   - `puzzle_variants`: extra board types such as hexes, walls and warps.
2. Put the YAML in the `Players` folder, generate, and host the game (or upload it to archipelago.gg).
3. **Connect.** Open `index.html` in your browser. Enter the server address (for example `localhost:38281`),
   your slot name (`Player1`) and the password if the room has one, then click Connect.
4. **Start.** Level 1 is open from the start. Solve a board to send its check. Items you receive unlock
   further levels and stages. Click "Try it out" on the connect screen to play a few boards offline first.
5. **Undo.** Press Ctrl+Z (Cmd+Z on a Mac), or tap Undo on a phone, to take back your last stroke. Undo never
   counts as leaving the stage, so it never sends a DeathLink.

How unlocking, checks and the goal work: [docs/LOGIC.md](docs/LOGIC.md).

## Logs

If something goes wrong, click **Download log** at the bottom of the client's connect and level page and attach
the file to your bug report. The log never contains your password. For extra detail, open the page with `?debug`
added to its address first. Also say your Archipelago version and your options (the YAML, without any password).

## Known issues

- The largest worlds (50 levels of 100 stages) take one to two minutes to generate with stage sanity 3 and one
  item per stage. A `stage_unlock_block_size` of 5 brings that down to seconds.
- Strict mode is a deliberate rule, not a bug: it refuses to mark a puzzle complete if any pipe runs parallel
  to itself, so you solve it the way it was built.

## More

- [Options](docs/OPTIONS.md)
- [Items, locations, unlocking and goals](docs/LOGIC.md)
- [Developing and building](docs/DEVELOPING.md)
- Report bugs on this repository's issue page.
