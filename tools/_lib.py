# SPDX-License-Identifier: Apache-2.0
"""Shared code for tools/check, tools/explain and the scaffolds: load the
catalog, resolve SoC / controller / part facts, resolve pin labels, the
canonical form and the hardware linter. Standard library only, except
jsonschema for `check schema`."""

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIRS = ("socs", "controllers", "parts", "devices")

# USB IN interrupt endpoints each firmware preset asks for: one per HID
# interface (remappr-firmware dts/remappr/keyboard-hid.dtsi + control-hid.dtsi,
# dongle.dtsi, boards/*_mouse.overlay / *_joystick.overlay). `optional` is
# dropped first when the budget is short (the U575 keyboard runs without its
# pointer interface this way).
PRESET_INTERFACES = {
    "keyboard": {"required": ["hid_kbd", "hid_nkro", "hid_consumer", "hid_sysctrl", "hid_ctrl"], "optional": ["hid_mouse"]},
    "mouse": {"required": ["hid_mouse", "hid_ctrl"], "optional": []},
    "joystick": {"required": ["hid_gamepad", "hid_ctrl"], "optional": []},
    "dongle": {"required": ["hid_kbd", "hid_nkro", "hid_mouse", "hid_consumer", "hid_system", "hid_ctrl", "hid_gamepad"], "optional": []},
}
POINTER = {"mouse": "hid_mouse", "joystick": "hid_gamepad"}
WIRED = ("usart", "uart")
LATER = ("i2c", "spi")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump(doc):
    """Canonical text: sorted keys, 2-space indent, LF, trailing newline."""
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def rel(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def data_files():
    for d in DATA_DIRS:
        yield from sorted((ROOT / d).rglob("*.json"))


def kind_of(path):
    """Which schema a data file follows."""
    parts = Path(path).resolve().relative_to(ROOT).parts
    return {"socs": "soc", "controllers": "controller", "parts": "part", "devices": "device"}.get(parts[0])


CONFIG_KIND = "remappr.keymap"


def is_config(doc):
    """A board-gen config (the client's canonical `remappr.keymap` document,
    which remappr-board-gen reads as it is) rather than the flat §4.2 form
    of schema/device.schema.json. Catalog products are configs: only they
    carry the layout, default keymap and peripheral wiring board-gen emits."""
    return isinstance(doc, dict) and doc.get("kind") == CONFIG_KIND


def config_devices(root=ROOT):
    """[(path, doc)] for every board-gen config under devices/."""
    out = []
    for p in sorted((root / "devices").rglob("device.json")):
        doc = load(p)
        if is_config(doc):
            out.append((p, doc))
    return out


def merge_bundle(src, slug, out):
    """Moves one board-gen bundle into the shared generated/ tree: build.json
    becomes <slug>.build.json beside boards/ (its paths stay relative to the
    tree), every other file keeps its path. Two devices may share a file (a
    controller's memory map) only byte for byte. Returns the conflicts."""
    errs = []
    for f in sorted(x for x in Path(src).rglob("*") if x.is_file()):
        r = f.relative_to(src).as_posix()
        dest = Path(out) / (f"{slug}.build.json" if r == "build.json" else r)
        data = f.read_bytes()
        if dest.exists() and dest.read_bytes() != data:
            errs.append(f"{dest.relative_to(out).as_posix()} is also written, differently, by another device")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return errs


def tree_diff(new, old):
    """What differs between two folders, as `+ added`, `- removed`, `~ changed`."""
    def files(d):
        d = Path(d)
        return {f.relative_to(d).as_posix(): f for f in d.rglob("*") if f.is_file()} if d.is_dir() else {}
    a, b = files(new), files(old)
    out = [f"+ {k}" for k in sorted(a.keys() - b.keys())] + [f"- {k}" for k in sorted(b.keys() - a.keys())]
    return out + [f"~ {k}" for k in sorted(a.keys() & b.keys()) if a[k].read_bytes() != b[k].read_bytes()]


def safe_path(p):
    return bool(p) and not p.startswith("/") and ".." not in Path(p).parts


def git_updated_at(path):
    """Last commit touching path, UTC ISO-8601, or None when never committed."""
    out = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%ct", "--", str(path)],
                         capture_output=True, text=True, check=False).stdout.strip()
    if not out:
        return None
    return datetime.fromtimestamp(int(out), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Catalog:
    def __init__(self, root=ROOT):
        self.families, self.socs, self.controllers, self.parts = {}, {}, {}, {}
        self.paths = {}
        for p in sorted((root / "socs").rglob("*.json")):
            d = load(p)
            (self.families if p.name == "family.json" else self.socs)[d["id"]] = d
            self.paths[("family" if p.name == "family.json" else "soc", d["id"])] = p
        for p in sorted((root / "controllers").rglob("controller.json")):
            d = load(p)
            self.controllers[d["id"]] = d
            self.paths[("controller", d["id"])] = p.parent
        for p in sorted((root / "parts").rglob("*.json")):
            d = load(p)
            self.parts[d["id"]] = d
            self.paths[("part", d["id"])] = p

    def soc(self, soc_id):
        """SoC facts with its family's merged under them (the SoC wins)."""
        s = self.socs.get(soc_id)
        if s is None:
            return None
        fam = self.families.get(s["family"], {})
        out = {k: v for k, v in fam.items() if k not in ("$schema", "id", "name")}
        out.update({k: v for k, v in s.items() if k != "$schema"})
        out["familyName"] = fam.get("name")
        return out

    def controller(self, ref, variant=None):
        """Controller facts, hydrated: its SoC's ROM bootloader is the default
        update.bootloader. `ref` may carry a `<source>:` prefix (ignored here:
        this catalog is the only source)."""
        cid = ref.split(":", 1)[-1]
        c = self.controllers.get(cid)
        if c is None:
            return None
        c = json.loads(json.dumps(c))
        if variant:
            c.update(c.get("variants", {})[variant])
        soc = self.soc(c["soc"]) or {}
        upd = c.setdefault("update", {})
        if "bootloader" not in upd and soc.get("romBootloader"):
            upd["bootloader"] = soc["romBootloader"]
            c["_bootloaderFrom"] = "soc"
        return c


# ---- pins -----------------------------------------------------------------

def _soc_re(soc):
    # JSON keeps JS named groups (?<n>...); Python spells them (?P<n>...).
    return re.compile(re.sub(r"\(\?<(?=[A-Za-z])", "(?P<", soc["pinLabel"]["pattern"]))


def soc_pin(label, soc):
    """A SoC pin label → (canonical label, dt phandle+pin) or None."""
    m = _soc_re(soc).match(label.strip().upper())
    if not m:
        return None
    g = m.groupdict()
    pin = int(g["pin"])
    if pin > soc["pinLabel"]["maxPin"]:
        return None
    port = g.get("port")
    dt = soc["pinLabel"]["dt"].replace("{port:lower}", (port or "").lower()).replace("{port}", port or "").replace("{pin}", str(pin))
    return m.group(0), dt


def resolve_pin(label, controller, soc):
    """A device pin label → (soc pin, dt ref) or None. Header labels first
    (D4 on a nice!nano), then the SoC's own form (P0.13, PA3, GP4)."""
    pins = (controller or {}).get("pins")
    if pins:
        up = label.strip().upper()
        for alias in sorted(pins["aliases"], key=len, reverse=True):
            if up.startswith(alias.upper()) and up[len(alias):].isdigit():
                n = str(int(up[len(alias):]))
                if n in pins["header"]:
                    sp = soc_pin(pins["header"][n], soc)
                    if sp and pins.get("connector"):
                        return sp[0], f"{pins['connector']} {n}"
                    return sp
    return soc_pin(label, soc)


# ---- canonical form ---------------------------------------------------------

def _empty(v):
    return v is None or v == {} or v == []


def _strip_empty(v, path, notes):
    if isinstance(v, dict):
        out = {}
        for k, x in v.items():
            x = _strip_empty(x, f"{path}.{k}" if path else k, notes)
            if _empty(x):
                notes.append((f"{path}.{k}" if path else k) + ": empty, dropped")
                continue
            out[k] = x
        return out
    if isinstance(v, list):
        return [_strip_empty(x, f"{path}[{i}]", notes) for i, x in enumerate(v)]
    return v


def _subschema(schema, root):
    while isinstance(schema, dict) and "$ref" in schema:
        schema = root["$defs"][schema["$ref"].split("/")[-1]]
    return schema or {}


def _strip_defaults(doc, schema, root, path, notes):
    """Drop values equal to the schema's `default`."""
    schema = _subschema(schema, root)
    if isinstance(doc, dict):
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties")
        for k in list(doc):
            sub = _subschema(props.get(k, extra if isinstance(extra, dict) else {}), root)
            if "default" in sub and doc[k] == sub["default"]:
                notes.append(f"{path}{k}: equals the schema default {json.dumps(sub['default'])}")
                del doc[k]
            else:
                _strip_defaults(doc[k], sub, root, f"{path}{k}.", notes)
    elif isinstance(doc, list):
        for i, x in enumerate(doc):
            _strip_defaults(x, schema.get("items", {}), root, f"{path}{i}.", notes)


def _strip_part_defaults(holder, cat, path, notes):
    part = cat.parts.get(holder.get("part"), {})
    defaults = part.get("defaults", {})
    for k in [k for k in holder if k in defaults and holder[k] == defaults[k]]:
        notes.append(f"{path}{k}: equals the {part['id']} default")
        del holder[k]
    settings = holder.get("settings", {})
    for k in [k for k in settings if k in defaults and settings[k] == defaults[k]]:
        notes.append(f"{path}settings.{k}: equals the {part['id']} default")
        del settings[k]


def _strip_device(doc, cat, path, notes):
    for holder, p in [(doc.get("leds"), f"{path}leds.")] + [(x, f"{path}parts.{i}.") for i, x in enumerate(doc.get("parts", []))]:
        if holder:
            _strip_part_defaults(holder, cat, p, notes)
    if doc.get("flashmap") == "default" and doc.get("controller"):
        notes.append(f"{path}flashmap: \"default\" is the controller's default map")
        del doc["flashmap"]


def canonicalize(path, doc, cat):
    """(canonical doc, notes). Strips empty containers, schema defaults,
    part defaults and facts the controller/SoC already supply."""
    doc = json.loads(json.dumps(doc))
    notes = []
    kind = kind_of(path)
    if kind == "device":
        root = load(ROOT / "schema" / "device.schema.json")
        _strip_defaults(doc, root, root, "", notes)
        _strip_device(doc, cat, "", notes)
        for side in ("left", "right"):
            s = doc.get("sides", {}).get(side)
            if s:
                _strip_device(s, cat, f"sides.{side}.", notes)
    elif kind == "controller":
        soc = cat.soc(doc.get("soc", "")) or {}
        upd = doc.get("update", {})
        if soc.get("romBootloader") and upd.get("bootloader") == soc["romBootloader"]:
            notes.append(f"update.bootloader: {soc['romBootloader']} is the SoC's ROM bootloader (inherited)")
            del upd["bootloader"]
    doc = _strip_empty(doc, "", notes)
    return doc, notes


# ---- hardware linter ------------------------------------------------------

class Report:
    def __init__(self):
        self.errors, self.warnings, self.info = [], [], []

    def error(self, m):
        self.errors.append(m)

    def warn(self, m):
        self.warnings.append(m)

    def note(self, m):
        self.info.append(m)


def usb_budget(personality, soc):
    """(interfaces kept, interfaces dropped, IN endpoints usable) or None
    when the SoC has no USB device port."""
    usb = soc.get("usb")
    if not usb:
        return None
    want = PRESET_INTERFACES[personality]
    have = usb["endpoints"]["in"]
    keep = list(want["required"])
    dropped = []
    for i in want["optional"]:
        (keep if len(keep) < have else dropped).append(i)
    return keep, dropped, have


def device_images(doc):
    """[(node name, image fields)] — one per firmware image the device builds."""
    if "sides" in doc:
        return [(s, doc["sides"][s]) for s in ("left", "right")]
    return [("main", doc)]


def lint_image(node, img, doc, dev_dir, cat, rep):
    """Lint one image (a device, or one side of a split). Returns the
    resolved view explain prints."""
    personality = doc["personality"]
    where = "" if node == "main" else f"sides.{node}: "
    view = {"node": node, "pins": [], "controller": None, "soc": None}
    if img.get("controller"):
        ctrl = cat.controller(img["controller"])
        if ctrl is None:
            rep.error(f"{where}controller {img['controller']!r} is not in the catalog")
            return view
        soc = cat.soc(ctrl["soc"])
        view["controller"] = ctrl
    else:
        ctrl = None
        soc = cat.soc(img.get("soc", ""))
        if soc is None:
            rep.error(f"{where}soc {img.get('soc')!r} is not in the catalog")
            return view
        root = img.get("boardRoot")
        if root and not (dev_dir / root).is_dir():
            rep.error(f"{where}boardRoot {root!r} does not exist next to the device")
    if soc is None:
        rep.error(f"{where}controller's soc is not in the catalog")
        return view
    view["soc"] = soc

    used = {}
    reserved = {}
    for r in (ctrl or {}).get("reservedPins", []):
        sp = soc_pin(r["pin"], soc)
        if sp:
            reserved[sp[0]] = r["use"]

    def take(label, use):
        r = resolve_pin(label, ctrl, soc)
        if r is None:
            form = soc["pinLabel"]["form"]
            hint = f" or a header label ({', '.join(a + 'N' for a in ctrl['pins']['aliases'] if a)})" if ctrl and ctrl.get("pins") else ""
            rep.error(f"{where}{use}: pin {label!r} is not a pin of this board (SoC form {form}{hint})")
            return
        sp, dt = r
        view["pins"].append((label, sp, dt, use))
        if sp in used:
            rep.error(f"{where}pin {label} ({sp}) is used twice: {used[sp]} and {use}")
        else:
            used[sp] = use
        if sp in reserved:
            rep.error(f"{where}{use}: pin {label} ({sp}) is reserved on this controller: {reserved[sp]}")

    m = img.get("matrix")
    if m:
        for i, p in enumerate(m["rows"]):
            take(p, f"matrix row {i}")
        for i, p in enumerate(m["cols"]):
            take(p, f"matrix col {i}")
    for i, p in enumerate(img.get("direct", [])):
        take(p, f"direct key {i}")

    leds = img.get("leds")
    if leds:
        part = cat.parts.get(leds["part"])
        if part is None or part["category"] != "leds":
            rep.error(f"{where}leds.part {leds['part']!r} is not an LED part in the catalog")
        take(leds["pin"], f"leds ({leds['part']}) data")
        if part and part.get("bus") == "spi" and not soc.get("ws2812"):
            rep.error(f"{where}leds: no proven WS2812 SPI frames for the {soc['id']} family")

    for i, pr in enumerate(img.get("parts", [])):
        part = cat.parts.get(pr["part"])
        label = pr.get("id", pr["part"])
        if part is None:
            rep.error(f"{where}parts[{i}]: part {pr['part']!r} is not in the catalog")
            continue
        if not part.get("compatible"):
            rep.error(f"{where}parts[{i}]: {part['name']} has no Remappr driver yet")
        roles = part["pins"]
        for r in roles["required"]:
            if r not in pr["pins"]:
                rep.error(f"{where}parts[{i}] ({label}): pin role {r!r} is required")
        for r, p in pr["pins"].items():
            if r not in roles["required"] + roles.get("optional", []):
                rep.error(f"{where}parts[{i}] ({label}): unknown pin role {r!r} (roles: {', '.join(roles['required'] + roles.get('optional', []))})")
            take(p, f"{label}.{r}")

    comm = img.get("communication", {})
    nb = comm.get("nodeBus")
    if nb:
        t = nb["transport"]
        if t == "usart" and not soc.get("hasUsart"):
            rep.warn(f"{where}nodeBus: {soc['id']} has no USART; the node bus falls back to a plain UART on {nb['bus']}")
        elif t in ("esb", "ble") and t not in soc.get("radio", []):
            rep.error(f"{where}nodeBus: transport {t} needs a radio; {soc['id']} has none")
        elif t in LATER:
            rep.error(f"{where}nodeBus: transport {t} is reserved for later (no firmware support)")
    wl = comm.get("wireless")
    if wl:
        radio = set(soc.get("radio", []))
        cp = wl.get("coproc")
        if cp:
            cc = cat.controller(cp["controller"])
            if cc is None:
                rep.error(f"{where}wireless.coproc: controller {cp['controller']!r} is not in the catalog")
            else:
                radio |= set((cat.soc(cc["soc"]) or {}).get("radio", []))
                if not (cat.soc(cc["soc"]) or {}).get("radio"):
                    rep.error(f"{where}wireless.coproc: {cc['id']} has no radio")
            take(cp["cs"], "coproc SPI CS")
            take(cp["irq"], "coproc IRQ")
        for p in wl["protocols"]:
            if p not in radio:
                rep.error(f"{where}wireless: {p} needs a radio that runs it; {soc['id']} has {', '.join(sorted(radio)) or 'none'}" + ("" if cp else " (add wireless.coproc?)"))

    budget = usb_budget(personality, soc)
    view["usb"] = budget
    if budget:
        keep, dropped, have = budget
        need = len(PRESET_INTERFACES[personality]["required"])
        if need > have:
            pointer = POINTER.get(personality)
            if pointer:
                rep.error(f"{where}USB: the {personality} needs its pointer interface {pointer} plus control ({need} IN endpoints); {soc['id']} has {have}")
            else:
                rep.error(f"{where}USB endpoint budget: {personality} needs {need} IN endpoints, {soc['id']} has {have} (excl. EP0)")
        elif dropped:
            rep.note(f"{where}USB: {', '.join(dropped)} dropped to fit {have} IN endpoints on {soc['id']}")
    elif personality == "dongle":
        rep.error(f"{where}a dongle needs a USB device port; {soc['id']} has none")

    fm = img.get("flashmap")
    if ctrl:
        maps = ctrl.get("update", {}).get("flashmaps", {})
        if fm and fm not in maps:
            rep.error(f"{where}flashmap {fm!r} is not one of {ctrl['id']}'s maps ({', '.join(maps) or 'none'})")
        if not fm and not maps:
            rep.warn(f"{where}{ctrl['id']} has no memory map: the build keeps the board's stock map and the config store stays off (J4)")
        view["flashmap"] = (fm or "default", (cat.paths[("controller", ctrl["id"])] / maps[fm or "default"])) if maps.get(fm or "default") else None
    elif "soc" in img:
        if not fm:
            rep.warn(f"{where}no flashmap: the custom board's own map is used")
            view["flashmap"] = None
        elif not (dev_dir / fm).is_file():
            rep.error(f"{where}flashmap {fm!r} does not exist next to the device")
            view["flashmap"] = None
        else:
            view["flashmap"] = (fm, dev_dir / fm)
    return view


def lint_device(path, doc, cat):
    rep = Report()
    dev_dir = Path(path).resolve().parent
    if doc["personality"] == "dongle" and doc.get("communication", {}).get("wireless", {}).get("role") != "receiver":
        rep.error("a dongle sets communication.wireless.role = \"receiver\"")
    sp = doc.get("split")
    if sp:
        if sp["link"] in WIRED and not sp.get("bus"):
            rep.error(f"split.link {sp['link']} needs split.bus (the UART both halves use)")
        if sp["link"] in LATER:
            rep.error(f"split.link {sp['link']} is reserved for later (no firmware support)")
        if sp["link"] == "ble":
            rep.warn("split.link ble: the BLE peer link is not bench-proven for split halves yet")
    views = [lint_image(n, img, doc, dev_dir, cat, rep) for n, img in device_images(doc)]
    if sp and sp["link"] in ("esb", "ble"):
        for v in views:
            if v["soc"] and sp["link"] not in v["soc"].get("radio", []):
                rep.error(f"sides.{v['node']}: split.link {sp['link']} needs a radio; {v['soc']['id']} has none")
    return rep, views


def config_controller(doc, cat):
    """The catalog controller a config's board.controller names (by id or by
    full target), None for a custom board, or the unknown ref as a str."""
    ref = (doc.get("board") or {}).get("controller")
    if not isinstance(ref, str):
        return None
    c = cat.controller(ref)
    if c is None:
        c = next((x for x in cat.controllers.values() if x["target"] == ref.split(":", 1)[-1]), None)
    return c if c is not None else ref


def lint_config(path, doc, cat):
    """What the catalog itself must hold for a board-gen config. The hardware
    checks are the client's: board-gen runs its linter in `check generate`."""
    rep = Report()
    slug = (doc.get("keyboard") or {}).get("id", "")
    if not re.fullmatch(r"[a-z][a-z0-9_]*", slug):
        rep.error(f"keyboard.id {slug!r} is the shield name: snake_case, starting with a letter")
    c = config_controller(doc, cat)
    if isinstance(c, str):
        rep.error(f"board.controller {c!r} is not in the catalog (by id or target)")
    elif c is None and not isinstance((doc.get("board") or {}).get("controller"), dict):
        rep.error("board.controller is required (a catalog controller, or a custom board object)")
    return rep


def lint_controller(path, doc, cat):
    rep = Report()
    folder = Path(path).resolve().parent
    if folder.name != doc["id"]:
        rep.error(f"folder name {folder.name!r} must equal id {doc['id']!r}")
    soc = cat.soc(doc["soc"])
    if soc is None:
        rep.error(f"soc {doc['soc']!r} is not in the catalog")
        return rep
    files = [doc.get("dtsi")] + list(doc.get("update", {}).get("flashmaps", {}).values())
    for v in doc.get("variants", {}).values():
        files += list(v.get("update", {}).get("flashmaps", {}).values())
    for f in filter(None, files):
        if not safe_path(f):
            rep.error(f"path {f!r} must be relative and must not contain '..'")
        elif not (folder / f).is_file():
            rep.error(f"{f} does not exist")
    for r in doc.get("reservedPins", []):
        if not soc_pin(r["pin"], soc):
            rep.error(f"reservedPins: {r['pin']!r} is not a {soc['id']} pin ({soc['pinLabel']['form']} form)")
    for n, p in doc.get("pins", {}).get("header", {}).items():
        if not soc_pin(p, soc):
            rep.error(f"pins.header.{n}: {p!r} is not a {soc['id']} pin")
    rp = doc.get("update", {}).get("entryResetPin")
    if rp and not soc_pin(rp, soc):
        rep.error(f"update.entryResetPin {rp!r} is not a {soc['id']} pin")
    if doc.get("footprint"):
        for side in ("left", "right"):
            for pad in doc["footprint"][side]:
                if re.search(r"\d", pad) and not resolve_pin(pad, doc, soc) and pad not in ("3V3", "5V", "3V3_EN"):
                    rep.error(f"footprint.{side}: {pad!r} is neither a pin label nor a power pad")
    return rep


def lint_soc(path, doc, cat):
    rep = Report()
    if "family" in doc and doc["family"] not in cat.families:
        rep.error(f"family {doc['family']!r} has no family.json")
    if "family" in doc and Path(path).parent.name != doc["family"]:
        rep.error(f"a {doc['family']} SoC lives in socs/<vendor>/{doc['family']}/")
    if Path(path).name not in ("family.json", f"{doc['id']}.json"):
        rep.error(f"file name must be {doc['id']}.json")
    return rep


def lint_part(path, doc, cat):
    rep = Report()
    if Path(path).parent.name != doc["category"] or Path(path).stem != doc["id"]:
        rep.error(f"a {doc['category']} part lives at parts/{doc['category']}/{doc['id']}.json")
    return rep
