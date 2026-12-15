# Outpost Duffel Bag Fix

> **Retired.** Barotrauma 1.15.38.1 fixes this bug in the base game, so you no longer need this mod and can unsubscribe. Its 13 items are copies from 1.15.34.1 and are no longer updated. On 1.15.38.1 the copy of the chaos bazooka cell already lacks the inventory icon the game added. The rest of this page describes 1.15.34.1.

A small XML fix for a vanilla bug in Barotrauma 1.15.34.1 with the Home & Harbor DLC. At every round start in your player-owned outpost, dwellers carrying certain items leave a new duffel bag behind. The bag holds a duplicate round or charge (an SMG round, for example). With a fuel rod, the bag is empty and the duplicate bolt lies beside it. The bags pile up round after round.

This mod contains no code and changes no numbers. It overrides the 13 items that have this container setup, each copied from the current game, and adds one attribute, `SpawnWithIdOnce="true"`, to the container that holds the item's ammunition.

The developers fixed this in hotfix 1.15.38.1 ([FakeFishGames/Barotrauma#18464](https://github.com/FakeFishGames/Barotrauma/issues/18464)). The game now puts an item's saved contents back first and only then fills what is still empty.

Status: tested in single player on a Home & Harbor player outpost: after clearing the old bags, no new bags appeared on reload. Multiplayer is not tested.

## The bug

A player-owned outpost keeps its dwellers between rounds and restores each one's saved inventory at round start. An item whose container has `SpawnWithId` (an SMG magazine spawns with its round) spawns those contents again while it is being restored. The saved round is then put back, finds the slot taken, and the game makes a duffel bag to hold it.

The cause chain, in [FakeFishGames/Barotrauma](https://github.com/FakeFishGames/Barotrauma) at commit `f2e2ea8` (paths starting `BarotraumaClient/` are under `Barotrauma/`; other engine paths are under `Barotrauma/BarotraumaShared/SharedSource/`; paths marked `DLC:` are under `DLC/Home & Harbor/SharedSource/`):

1. When the game saves, every living character's inventory, dwellers included, is rewritten from the live items: `BarotraumaClient/ClientSource/GameSession/GameModes/SinglePlayerCampaign.cs:665-666` → `Characters/Character.cs:5849` (`item.Save`). A dweller's data is saved with that inventory (`DLC: Outposts/OutpostDwellerInfo.cs:125`).
2. At round start, the restored dwellers are spawned while the level is generated (`GameSession/GameSession.cs:734` → `DLC: Outposts/OutpostBuilder.cs:442`). The new round's entity spawner is only created later (`GameSession.cs:867`). `DLC: Outposts/OutpostDwellerManager.cs:734-735` → `GameSession/CrewManager.cs:485-487` → `Character.SpawnInventoryItems`.
3. `Characters/Character.cs:6001` loads each saved item. Loading finishes with `Items/Item.cs:4758` → `Items/Components/ItemContainer.cs:1184` → `TrySpawnAlwaysContainedItems`. No spawner exists yet, so in single player the contents are created on the spot (`ItemContainer.cs:1253`, `:1276-1277`): the magazine gets a new round.
4. The saved round is placed next (`Character.cs:6067`). The slot already holds the new round, so it does not fit, and `Character.cs:6106` creates a duffel bag for it in the outpost. A fuel-rod bolt is not a small item and does not fit in the bag, so that bag stays empty and the bolt stays loose.
5. A player-owned outpost saves its loose items (`DLC: Outposts/PersistentOutpostData.cs:887-896`), so the bag is kept. The magazine is saved with its new round, so the next restore repeats the whole thing.

The player's own crew is restored after the spawner exists. Their duplicate goes through the spawn queue, which does not spawn into a full container, so the crew is not affected. Multiplayer always takes that queued path (`ItemContainer.cs:1254-1261`), so it should not be affected either (read from the source, not tested).

## What the fix changes

With `SpawnWithIdOnce="true"`, the game saves the flag that says the contents were already spawned (`ItemContainer.cs:1355-1357`), and reads it back before the item finishes loading (`Item.cs:4631` → `ItemContainer.cs:1334-1336`). `TrySpawnAlwaysContainedItems` then returns at once (`ItemContainer.cs:1239`), so a restored item keeps its saved contents and spawns nothing. A new item (bought, crafted, looted or spawned) starts with the flag off, so it still spawns its round once (`ItemContainer.cs:1287`).

Any item a dweller carries can trigger the bug. Dwellers start with their own gear, and you can give any item to a crew member and then move them to your outpost; the whole inventory moves with them (`DLC: Outposts/OutpostDwellerManager.cs:837-853`). So the mod covers every vanilla and Home & Harbor item whose container has `SpawnWithId` without `SpawnWithIdOnce`:

| Item | Notes |
|---|---|
| SMG magazine (`smgmagazine`) | Outpost security NPCs carry it, including Home & Harbor's player-outpost security |
| Assault rifle magazine (`assaultriflemagazine`) | The hireable Coalition security officer veteran carries it |
| HMG magazine (`hmgmagazine`) | |
| Fuel Rod, the uranium rod (`fuelrod`) | Engineer job gear; the bolt it holds is the nuclear gun's projectile |
| Thorium fuel rod (`thoriumfuelrod`) | |
| Fulgurium fuel rod (`fulguriumfuelrod`) | |
| Volatile fulgurium fuel rod (`fulguriumfuelrodvolatile`) | |
| Alien power cell (`alienpowercell`) | |
| Funbringer 3000 clown exosuit (`clownexosuit`) | Its banana-peel launcher |
| Railgun canister shell (`railguncanistershell`) | Carried in the hands |
| Gloop container (`gloopcontainer`, Home & Harbor) | The hireable Descendant security officers and captains carry it |
| Kinetic Carbine Slug (`kineticcarbineammocontainer`, Home & Harbor) | |
| Chaos bazooka cell (`chaosbazookacell`, Home & Harbor) | |

The depleted-fuel SMG magazine (`smgmagazinedepletedfuel`) is a variant of the SMG magazine, so it gets the fix too.

Not covered: items from other mods with the same container setup. They can still leave bags if a dweller carries one.

## Side effects

- **One last batch of bags.** Items already in your save don't carry the new flag yet. On the first outpost round with the mod, each affected dweller leaves one more bag. The flag is saved after that round, so clear the bags once more and they stop.
- **No refill on load.** These items no longer refill their contents when loaded. Vanilla never relies on that. The magazines, fuel rods, power and bazooka cells and the clown exosuit each make their next round when fired. Kinetic carbine ammunition is used up by its one shot, a fired railgun canister shell drops to condition 0, and gloop recharges itself. Combining magazines only moves condition between them, and an item at condition 0 is never refilled in vanilla either.
- **Removing the mod** brings back vanilla behaviour. On 1.15.34.1 that includes the bags; 1.15.38.1 has the game's own fix. The saved flag is ignored without `SpawnWithIdOnce`.
- **Multiplayer:** the server and every player need the mod, like any content package.

## Load order

An `<Override>` wins over the vanilla or Home & Harbor definition wherever the mod sits in the list. Only another mod that overrides one of these items matters: the mod higher in the list wins for that item. Put this mod above such a mod to keep the fix, or below it to keep that mod's version of the item (which then still makes bags).

Home & Harbor is an optional dependency. The three Home & Harbor item overrides load only when the DLC is enabled, through a `FileGroup` in `filelist.xml` (the game checks dependencies against the enabled packages, the DLC included, before loading: `ContentManagement/ContentPackageManager.cs:163`, `ContentManagement/ContentPackage/ContentPackage.cs:716`). The other ten load without it.

## Clearing the bags you already have

- **Empty bags:** dock at your outpost, talk to the outpost mechanic and pick "Get rid of the empty duffel bags on my sub." It also clears subs and outposts connected to yours, and it removes only empty bags.
- **Bags with something inside:** empty them by hand, then let the mechanic remove them, or sell or drop what they hold. Pick up loose fuel-rod bolts by hand.
- **Console (Lua For Barotrauma):** `docs/workshop/description.bbcode` has two `cl_lua` lines, tested in single player: one removes empty duffel bags in the outpost, the other removes bags holding nothing but SMG rounds. They skip your sub and anything a person carries, but also catch matching bags you stored in outpost lockers. Back up your save first.

Clear the bags after the first round with the mod (see "One last batch of bags" above).

## Building

The XML under `OutpostDuffelBagFix/` is generated; never edit it by hand. The tools need Python 3.10 or later. After a game or DLC update, run from the repo root:

```
python -I -B tools/build.py
python -I -B tests/verify.py
```

Both find the game in `BAROTRAUMA_DIR` or a default Steam folder, or take the install folder as the first argument. `verify.py` fails on any change besides the planned one, on game drift (the copies no longer match the installed game), and when the game gains or loses an item with this container setup.

`tools/workshop_preview.py` draws `docs/workshop/preview.png` from the game's own duffel bag and SMG round sprites and its Bebas Neue font. It needs Pillow.

## License

MIT for this repository's code and text. The overridden item definitions are generated copies of Barotrauma's own, which belong to FakeFish and Undertow Games; the MIT license does not cover them.
