# December 1, 2026 WebGL build

Run from the repository root:

```sh
python3 tools/fetch_build.py
python3 tools/inspect_game.py --named
```

The installer verifies the four decompressed Unity files against pinned
SHA-256 hashes. The indexer reads those files without modifying them. It
reconstructs WASM data segments and the indirect function table, then joins
IL2CPP v31 method tokens to WASM bodies through each assembly's code
generation module. This parser is specific to the pinned build.

For the optional scene report, run:

```sh
uv run --with UnityPy==1.25.4 tools/inspect_game.py --named --scenes
```

## Generated files in `build/index/`

| File | Contents |
| --- | --- |
| `methods.tsv` | 2,315 `Assembly-CSharp` method signatures, tokens, slots, indices and body locations |
| `fields.tsv` | 2,131 game fields, their types, storage and byte offsets |
| `symbols.tsv` | 37,029 methods across 48 assemblies, including Unity and library code |
| `components.tsv` | `--scenes`: 1,856 game script records with serialized object names and IDs |
| `debug.wasm` | `--named`: a separate copy with names for 25,360 functions |

```sh
rg '^PlayerController\b' build/index/methods.tsv
rg 'jumpHeight|moveSpeed|visionDistance|CurrentDificult|CurrentHP' build/index/fields.tsv
rg '^level1\s+\d+\s+NPCQuestController\b' build/index/components.tsv
awk -F '\t' '$6 == 46525' build/index/symbols.tsv
```

`function` is the WASM function index including imports. `table` is an
indirect-call slot. `body_offset` is a decimal file position at the local
declarations, after the size prefix. Field offsets are relative to the
instance or static storage. Generic types are shown by their definitions.

Of 2,315 game methods across 441 types, 2,299 map to 1,567 distinct bodies.
`shared_by` counts aliases across assemblies. In `debug.wasm`, a `shared_`
name represents only one alias. For instance, `PlayerController.TryClimb`
shares its function with 154 other methods.

## Changes from October

Unity still reports version `1.0.2`, but the module and metadata differ.
The December assembly adds 80 method records and 65 fields. The menu now
has Ghost, Normal and Hard modes. The save schema adds `CurrentDificult`
and `CurrentHP`. Keep the spelling used in the game. The level includes
five `Trap` components and the assembly includes `ObjectDropQuest` and
`TrapActivatNPCQuest`.

### Speed slider

`public/player-speed.js` uses `SceneController.Awake` (46417) to identify the
class pointer location at 3565852. The class holds its static storage pointer
at +92, with `instance` at +0. The instance's `Player` reference is at +36.
`PlayerController.Update` (46520) loads the settings reference at +64
and `PlayerSettings.moveSpeed` at +16. The October build used 3564560
and +60 respectively. Check both the method bodies and field layout when
updating. The wrapper verifies all three class names before changing speed.

In Chromium the default speed was 6, the crouch multiplier was 0.5, gravity
was 10, jump height was 6, and jump speed was 0.25. The slider at 2× changed
only the speed to 12. Reset restored 6.

### Other entry points

| System | Methods and WASM function indices |
| --- | --- |
| Difficulty | `DificultSelectPanel.OnClickButton` 46593, `PlayPress` 46594 |
| Movement | `PlayerInputModule.PCInputUpdate` 46548, `PlayerController.TryJump` 46525, `TeleportToPos` 46534 |
| Interaction | `PlayerInteractiveRaycast.DoRaycast` 46363, `TryInteractive` 46366 |
| NPCs | `NPCQuestController.IsFollowPlayer` 45768, `IsViewPlayerRaycast` 45782, `ForcePlayerFollow` 45780 |
| Saves | `GameController.SaveCurrentGame` 46183, `LoadGameSave` 46178, `PlayerSave.SetSaveData` 46395 |
| Items | `ItemSpawnHelper.SpawnItem` 46305, `Trap.SetSaveData` 46798 |

These indices identify compiled functions. They do not establish that a
method is callable from JavaScript through Unity's `SendMessage`.
