## What this adds or changes

<!-- One line: "controller nordic/foo", "device acme/bar", "part sensors/baz", or the schema/tool change. -->

## Checklist

- [ ] `tools/check all` passes locally (CI is a local gate: GitHub Actions is off).
- [ ] Every new JSON has `$schema` and `"schema": 1`, and is canonical (`tools/check canonical --write` fixes formatting).
- [ ] No `$ref` / JSON-in-JSON imports in a device; the device file is named `device.json` (no date in the name).
- [ ] `index.json` regenerated after the commit: `tools/check index --write`, committed separately.

### New controller

- [ ] Folder is `controllers/<vendor>/<zephyr board name>/`; `target` is the full Zephyr target with qualifiers.
- [ ] SoC exists under `socs/` (add it first if not).
- [ ] Every fact is from the board's own files (Zephyr board DTS, vendor schematic); the README links the source.
- [ ] Memory maps under `flashmap/`, referenced from `update.flashmaps`; no `..` or absolute paths.
- [ ] `controller.dtsi` only for what JSON cannot say (it shows a badge in the builder).

### New device

- [ ] `devices/<maker>/<device>/device.json`, kebab-case folder.
- [ ] Only author intent: no values the controller or schema already supply (`tools/check canonical` flags them).
- [ ] `tools/check lint` is clean (pins, reserved pins, USB endpoint budget, link transports).
- [ ] `tools/explain devices/<maker>/<device>/device.json` reads right.
- [ ] Built from JSON and flashed? Say on what hardware, or "build only".

### Schema change

- [ ] `schema` integer raised if a field changes meaning or is removed (minor = additions only).
- [ ] `device.schema.json` stays in sync with the client's zod export.
