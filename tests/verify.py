"""Check the built "Outpost Duffel Bag Fix" package against the installed game.

Fails if:
- any overridden item differs from the game's current definition in anything but
  SpawnWithIdOnce="true" on its SpawnWithId ItemContainer (and, for a Home & Harbor item,
  %ModDir% pointing at the DLC package): an extra delta, a missing one, or vanilla drift;
- the package is not what tools/build.py generates from the installed game now (byte for byte);
- the item set changed: the game gained or lost an item whose ItemContainer has SpawnWithId and
  no SpawnWithIdOnce, or an overridden item is no longer one of them;
- a variant inherits an overridden ItemContainer and is not listed, or a listed one does not;
- an asset path does not resolve, or a bare %ModDir% would point at this package;
- the filelist metadata, its optional DLC dependency or its FileGroup is wrong (element and
  attribute names compared case-exactly, since the game matches FileGroup, Dependency and
  Conditional exactly), or any XML does not parse.

Usage: python -I -B tests/verify.py [<Barotrauma install dir>] [built dir, default ./OutpostDuffelBagFix]
The install folder defaults to BAROTRAUMA_DIR, then the standard Steam folders.
"""

import filecmp
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_DIR / "tools"))
import build  # noqa: E402

# Named here independently of build.py, so a change there has to be made twice.
EXPECTED_ITEMS = {
    "smgmagazine", "assaultriflemagazine", "hmgmagazine", "fuelrod", "thoriumfuelrod", "fulguriumfuelrod",
    "fulguriumfuelrodvolatile", "alienpowercell", "clownexosuit", "railguncanistershell",
    "gloopcontainer", "kineticcarbineammocontainer", "chaosbazookacell",
}
EXPECTED_DLC_ITEMS = {"gloopcontainer", "kineticcarbineammocontainer", "chaosbazookacell"}
EXPECTED_VARIANTS = {"smgmagazinedepletedfuel"}
EXPECTED_FILES = {"filelist.xml", "Items/vanilla.xml", "Items/homeandharbor.xml"}
DLC_NAME = "Home & Harbor Expansion"
DLC_APPID = "3714450"
ONCE = "spawnwithidonce"

Delta = tuple[str, str, object]


def lower(el: ET.Element) -> dict[str, str]:
    """Return the element attributes with lowercased names."""
    return {k.lower(): v for k, v in el.attrib.items()}


def exact(el: ET.Element) -> tuple[object, dict[str, str]]:
    """Return the element's tag and attributes exactly as written."""
    return el.tag, dict(el.attrib)


def diff(game: ET.Element, built: ET.Element, path: str, out: list[Delta]) -> None:
    """Append every difference between two elements to out, as (path, kind, detail); names are case-exact."""
    if game.tag != built.tag:
        out.append((path, "tag", f"{game.tag} != {built.tag}"))
        return
    for k in sorted(set(game.attrib) | set(built.attrib)):
        if game.get(k) != built.get(k):
            out.append((path, "attr", (k, game.get(k), built.get(k))))
    if (game.text or "").strip() != (built.text or "").strip():
        out.append((path, "text", None))
    gk = [c for c in game if build.tag(c)]
    bk = [c for c in built if build.tag(c)]
    if len(gk) != len(bk):
        out.append((path, "children", f"{len(gk)} != {len(bk)}"))
    for i, (g, b) in enumerate(zip(gk, bk)):
        diff(g, b, f"{path}/{build.tag(g)}[{i}]", out)


def is_dlc_path_rewrite(detail: object) -> bool:
    """Return True for the planned %ModDir% -> %ModDir:<DLC>% change of one attribute value."""
    if not isinstance(detail, tuple):
        return False
    _, was, now = detail
    return (isinstance(was, str) and isinstance(now, str) and "%ModDir%" in was
            and now == was.replace("%ModDir%", "%ModDir:" + DLC_NAME + "%", 1) and now.count("%ModDir:") == 1)


def check_item(ident: str, game_el: ET.Element, built_el: ET.Element, from_dlc: bool, failures: list[str]) -> None:
    """Fail on any delta from the game definition besides the planned ones."""
    deltas: list[Delta] = []
    diff(game_el, built_el, ident, deltas)
    once = [d for d in deltas if d[1] == "attr" and isinstance(d[2], tuple) and str(d[2][0]).lower() == ONCE]
    others = [d for d in deltas if d not in once]
    if len(once) != 1 or not isinstance(once[0][2], tuple) or once[0][2][2] != "true" or once[0][2][1] is not None:
        failures.append(f"{ident}: want exactly one added SpawnWithIdOnce=\"true\", got {once}")
    else:
        # It must sit on the ItemContainer that has SpawnWithId, a direct child of the item.
        target = once[0][0]
        children = [c for c in built_el if build.tag(c)]
        ok = target.count("/") == 1
        if ok:
            idx = int(target.rsplit("[", 1)[1].rstrip("]"))
            ok = build.tag(children[idx]) == "itemcontainer" and bool(lower(children[idx]).get("spawnwithid"))
        if not ok:
            failures.append(f"{ident}: SpawnWithIdOnce added at {target}, not on the SpawnWithId ItemContainer")
    for path, kind, detail in others:
        if from_dlc and kind == "attr" and is_dlc_path_rewrite(detail):
            continue
        failures.append(f"{ident}: unplanned delta from the current game at {path}: {kind} {detail}")


def exists_ci(root: Path, rel: str, strict: bool) -> bool:
    """Return True if root/rel exists; with strict, every path part must match case too."""
    path = root
    for part in rel.replace("\\", "/").split("/"):
        if not part:
            continue
        if not path.is_dir():
            return False
        names = [p.name for p in path.iterdir()]
        match = [n for n in names if n == part] or ([] if strict else [n for n in names if n.lower() == part.lower()])
        if not match:
            return False
        path = path / match[0]
    return path.exists()


def check_paths(ident: str, el: ET.Element, game_dir: Path, failures: list[str]) -> None:
    """Fail on a texture or file path that does not resolve."""
    for sub in el.iter():
        for name, value in sub.attrib.items():
            if name.lower() not in ("texture", "file"):
                continue
            v = value.strip()
            prefix = "%ModDir:" + DLC_NAME + "%/"
            if v.lower().startswith("%moddir:"):
                ok = v.startswith(prefix) and exists_ci(build.dlc_dir(game_dir), v[len(prefix):], strict=True)
            elif "%moddir%" in v.lower():
                ok = False  # would resolve inside this package, which ships no assets
            else:
                ok = "/" in v and exists_ci(game_dir, v, strict=False)
            if not ok:
                failures.append(f"{ident}: asset path does not resolve: {name}={v}")


def check_filelist(built_dir: Path, game_dir: Path, failures: list[str]) -> None:
    """Fail on wrong package metadata, dependency or FileGroup (names compared case-exactly)."""
    try:
        root = ET.parse(built_dir / "filelist.xml").getroot()
    except (OSError, ET.ParseError) as e:
        failures.append(f"filelist.xml: {e}")
        return
    want_root = ("contentpackage", {"name": "Outpost Duffel Bag Fix", "modversion": "1.0.0", "corepackage": "false",
                                    "gameversion": build.game_version(game_dir)})
    if exact(root) != want_root:
        failures.append(f"filelist root {exact(root)} != {want_root}")
    kids = [exact(e) for e in root if build.tag(e)]
    want_kids = [("Dependency", {"identifier": "homeandharbor", "steamappids": DLC_APPID, "isoptional": "true"}),
                 ("Item", {"file": "%ModDir%/Items/vanilla.xml"}),
                 ("FileGroup", {})]
    if kids != want_kids:
        failures.append(f"filelist entries {kids} != {want_kids}")
    group = [e for e in root if e.tag == "FileGroup"]
    group_kids = [exact(e) for e in group[0] if build.tag(e)] if group else []
    want_group = [("Conditional", {"dependencies": "homeandharbor"}),
                  ("Item", {"file": "%ModDir%/Items/homeandharbor.xml"})]
    if group_kids != want_group:
        failures.append(f"FileGroup must load Items/homeandharbor.xml only with the DLC: {group_kids}")
    dlc = ET.parse(build.dlc_dir(game_dir) / "filelist.xml").getroot()
    if dlc.get("name") != DLC_NAME or dlc.get("steamappid") != DLC_APPID:
        failures.append(f"DLC package is {dlc.get('name')!r} / {dlc.get('steamappid')!r}, "
                        f"expected {DLC_NAME!r} / {DLC_APPID}")


def check_regenerates(built_dir: Path, game_dir: Path, failures: list[str]) -> None:
    """Fail unless tools/build.py regenerates the package byte for byte."""
    fresh = Path(tempfile.mkdtemp(prefix="duffelfix-verify-"))
    try:
        build.build(game_dir, fresh)
        for rel in sorted(EXPECTED_FILES):
            a, b = built_dir / rel, fresh / rel
            if not (a.is_file() and filecmp.cmp(a, b, shallow=False)):
                failures.append(f"{rel} is not what tools/build.py generates now: rebuild and review the diff")
    finally:
        shutil.rmtree(fresh, ignore_errors=True)


def check_items(built_dir: Path, game_dir: Path, failures: list[str]) -> dict[str, ET.Element]:
    """Check each built item against the game and return identifier -> built element."""
    items = build.all_items(game_dir)
    built: dict[str, ET.Element] = {}
    for rel, want_dlc in (("Items/vanilla.xml", False), ("Items/homeandharbor.xml", True)):
        try:
            root = ET.parse(built_dir / rel).getroot()
        except (OSError, ET.ParseError):
            continue
        if root.tag != "Items" or [c.tag for c in root if build.tag(c)] != ["Override"]:
            failures.append(f"{rel}: expected <Items> holding one <Override>")
        for ident, el in build.top_level_items(root):
            if ident in built:
                failures.append(f"{ident}: defined twice")
            built[ident] = el
            if ident not in items:
                failures.append(f"{ident}: not defined by the game")
                continue
            from_dlc = items[ident][1]
            if from_dlc != want_dlc or (ident in EXPECTED_DLC_ITEMS) != from_dlc:
                failures.append(f"{ident}: in {rel}, but its game definition is "
                                f"{'' if from_dlc else 'not '}Home & Harbor's")
            check_item(ident, items[ident][2], el, from_dlc, failures)
            check_paths(ident, el, game_dir, failures)
            merged = build.merged_containers(items, ident, {ident: el})
            spawning = [c for c in merged if c.get("spawnwithid")]
            if len(spawning) != 1 or spawning[0].get(ONCE, "").lower() != "true":
                failures.append(f"{ident}: the game would not see SpawnWithIdOnce=\"true\" on its SpawnWithId container")
    if set(built) != EXPECTED_ITEMS:
        failures.append(f"built items {sorted(built)} != {sorted(EXPECTED_ITEMS)}")

    variants = set(build.inheriting_variants(items, built))
    if variants != EXPECTED_VARIANTS or set(build.INHERITING_VARIANTS) != EXPECTED_VARIANTS:
        failures.append(f"variants inheriting an override: {sorted(variants)}, build lists "
                        f"{sorted(build.INHERITING_VARIANTS)}, expected {sorted(EXPECTED_VARIANTS)}")
    for v in sorted(variants):
        if not any(c.get("spawnwithid") and c.get(ONCE, "").lower() == "true"
                   for c in build.merged_containers(items, v, built)):
            failures.append(f"{v}: does not end up with SpawnWithIdOnce=\"true\"")
    return built


def main(game_dir: Path, built_dir: Path) -> int:
    """Run every check, print one FAIL line per failure and return the exit code."""
    failures: list[str] = []
    files = {p.relative_to(built_dir).as_posix() for p in built_dir.rglob("*") if p.is_file()}
    if files != EXPECTED_FILES:
        failures.append(f"package files {sorted(files)} != {sorted(EXPECTED_FILES)}")
    for rel in sorted(files):
        if rel.lower().endswith(".xml"):
            try:
                ET.parse(built_dir / rel)
            except ET.ParseError as e:
                failures.append(f"{rel} does not parse: {e}")

    check_filelist(built_dir, game_dir, failures)

    if set(build.ITEMS) != EXPECTED_ITEMS:
        failures.append(f"build.ITEMS {sorted(build.ITEMS)} != {sorted(EXPECTED_ITEMS)}")
    scanned = set(build.scan(game_dir))
    planned = set(build.ITEMS) | set(build.EXCLUDED)
    if scanned != planned:
        failures.append(f"items with SpawnWithId and no SpawnWithIdOnce changed: new {sorted(scanned - planned)}, "
                        f"gone {sorted(planned - scanned)}; classify them in build.ITEMS or build.EXCLUDED")
    if set(build.ITEMS) & set(build.EXCLUDED):
        failures.append(f"both overridden and excluded: {sorted(set(build.ITEMS) & set(build.EXCLUDED))}")

    built = check_items(built_dir, game_dir, failures)
    check_regenerates(built_dir, game_dir, failures)

    for f in failures:
        print("FAIL", f)
    print(f"{len(built)} items checked, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    game = build.find_game_dir(sys.argv[1] if len(sys.argv) > 1 else None)
    sys.exit(main(game, Path(sys.argv[2]) if len(sys.argv) > 2 else REPO_DIR / build.PACKAGE_DIR))
