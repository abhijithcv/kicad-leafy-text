# Leafy Text

A KiCad PCB action plugin that converts text — including footprint Reference
Designators and Values — into **negative (knocked-out) silkscreen zones**:
a filled background shape with the text's outline subtracted out. Useful for
clean, printer-friendly negative silkscreen labels (e.g. a white box with the
reference designator cut out down to bare mask).

Select one or more text items (or footprint fields) and run the plugin. You
choose independent horizontal/vertical margins and which corners of the
background shape get rounded.

Requires **KiCad 10.0+** (uses `pcbnew` SWIG APIs that were renamed in
9/10 — see "Bug fixes" below; not tested against KiCad 9).

## Install

**Plugin and Content Manager (recommended):** build the zip and install it
locally:

```
./build.sh
```

Then in KiCad: **Plugin and Content Manager → Install from File** → pick
`dist/com.agamrobotics.kicad.leafy-text-1.0.0.zip`.

**Manual / dev mode:** copy the contents of `plugins/` directly into your
KiCad `scripting/plugins/` folder (the one KiCad scans on startup).

## Bug fixes in this version

The zone's clearance was never actually applied: `SetZoneClearance()` /
`SetClearance()` don't exist on `ZONE` in KiCad 9/10 (renamed to
`SetLocalClearance`), so both calls silently failed and the zone kept the
board's default clearance instead of 0, leaving gaps around the knocked-out
text. Also fixed `SetPriority` → `SetAssignedPriority` and
`SetDoNotAllowCopperPour` → `SetDoNotAllowZoneFills` (both renamed in the
underlying API), and split a bundled `try/except` so one failing call no
longer silently skipped every flag after it. Verified by introspecting the
live KiCad 10.0.5 `pcbnew` module rather than relying on docs alone.

## License

MIT — see [LICENSE](LICENSE).
