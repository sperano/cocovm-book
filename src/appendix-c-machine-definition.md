# Appendix C. Machine Definition File Reference

If you see `disk0` twice in a machine definition, check the table heading.
The disk under `[media]` goes into a floppy drive on the CoCo. The disk under
`[drivewire]` answers requests over DriveWire. You can use both on the same
machine, and each drive can have its own image.

The manager reads `machines/<slug>.toml` under the configuration directory.
The *slug* is the filename stem. For the two directory roots and the life
of a saved machine, see [Chapter 21, *The Virtual Machine Manager*](ch21-the-virtual-machine-manager.md).

To return to the instruction where you left off, see
[Chapter 22, *Save States*](ch22-save-states.md). The definition here describes what to build at power-on.

## A complete definition

Suppose you want to boot Disk BASIC, keep a work disk in drive 0, and
collect DriveWire print jobs in a folder. Save the two blocks of Example C-1
in order as `machines/workbench.toml` under your configuration directory.
Put `work.dsk` and the `manuals` folder under `machines/workbench/` in
your data directory. The disk needs a controller, so slot 4 holds the FD-502
and the front-panel switch selects it at power-up.

```toml
schema = 1
name = "Workbench"
created = "2026-12-25"       # Keep the quotes. The manager reads a string.

[hardware]
variant = "coco3"
ram = "512k"
video = "ntsc"
display = "tv"               # Uses the TV settings below.

[media]
disk0 = "work.dsk"           # Local floppy drive 0.

[peripherals.cartridge]
kind = "mpi"
switch = 4                   # Start with the disk controller selected.
slots = [
    { kind = "rtc" },
    { kind = "empty" },
    { kind = "empty" },
    { kind = "fd502", dos_rom = "disk_basic" },
]

[drivewire]
enabled = true
named_objects = "docs"       # Refers to the share by name.

[[drivewire.shares]]
name = "docs"
path = "manuals"             # Guests can read this folder by default.

[drivewire.printer]
output = "folder"
folder = "jobs"              # Each job goes to the machine's jobs folder.
format = "text"

[ports]
serial = "printer"           # The built-in port goes to a DMP-105.
```
*Example C-1. A CoCo 3 with a Multi-Pak, a shared folder, and two print destinations (continued below).*

```toml
[ui]
kb_mode = "positional"
joy_right = "keys"
tv_overscan = 0              # Show the full picture.

[stats]
runtime_secs = 0             # The manager updates both counters.
starts = 0
```
*Example C-1 (continued). Input, TV picture, and usage counters.*

To send DriveWire jobs to the same DMP-105 as the built-in port, change
`output` to `"printer-port"`. You can then omit `folder` and `format`.
The built-in port can also print directly, even with DriveWire off.

## Identity and hardware

Write the top-level keys before the first table heading. Only `schema`,
`name`, and `[hardware]` are required at the top level. Throughout the
reference, quoted choices and paths are TOML strings. Omit an optional
table to get the defaults for all its keys.

| Top-level key | Type | Value and default |
|---|---|---|
| `schema` | Integer | Required. This build accepts only `1`. |
| `name` | String | Required. The title in the machine list. |
| `created` | String | Optional. Use `"YYYY-MM-DD"`. Missing or malformed dates sort after valid dates. |

In `[hardware]`, supply `variant`, `ram`, and `video` as strings. The table
gives the combinations accepted by `MachineConfig::validate` in
`crates/coco-core/src/config.rs`. The first choice in each of the last
two columns is the default.

| `variant` | `ram` | `video` | `display` | `vdg` |
|---|---|---|---|---|
| `"coco1"` | `"4k"`, `"16k"`, `"32k"`, `"64k"` | `"ntsc"` | `"cmp"`, `"tv"`, `"tv-bw"` | `"mc6847"` |
| `"coco2"` | `"16k"`, `"64k"` | `"ntsc"` | `"cmp"`, `"tv"`, `"tv-bw"` | `"mc6847t1"`, `"mc6847"` |
| `"coco3"` | `"128k"`, `"512k"`, `"2048k"` | `"ntsc"`, `"pal"` | `"rgb"`, `"cmp"`, `"tv"`, `"tv-bw"` | Omit. The GIME generates the characters. |

For `display`, `"composite"` also means `"cmp"`, and `"tv-color"` means
`"tv"`. Use `"tv-bw"` for a black-and-white set. The legacy string
`monitor` accepts `"rgb"` or `"composite"` and supplies the choice only
when you omit `display`. The defaults come from `display.rs` and
`defaults.rs` in `crates/coco-egui/src/`.

The optional `rom` string names a system ROM file. CoCoVM uses the
model's default ROM set when you omit it. A relative `rom` starts in
the process's working directory. Other relative paths in this reference
start in the machine's data directory. Absolute paths stand as written.

## Media and cartridges

Each `[media]` key is an optional path string. An omitted drive is empty.

| Key | Image |
|---|---|
| `disk0`, `disk1` | Floppies. Either key requires an FD-502 at launch, directly or in a Multi-Pak slot. |
| `vhd0`, `vhd1` | Virtual hard disks. |
| `tape` | Cassette image. Omit for no tape. |

Omit `[peripherals]` for an empty cartridge port. If you include it, supply
a `cartridge` table with a required string `kind`. The heading
`[peripherals.cartridge]` in Example C-1 opens that table directly.
The same choices apply inside a Multi-Pak, with two exceptions shown below.

| `kind` | Device and additional keys |
|---|---|
| `"none"` | Empty machine port. Use `"empty"` for an unused slot. |
| `"fd502"` | Disk controller. String `dos_rom` defaults to `"disk_basic"`. The other choice, `"hdb_dos_dw3"`, requires a CoCo 3 even with DriveWire off. |
| `"rompak"`, `"banked_rompak"`, `"gmc"` | Standard ROM Pak, banked ROM Pak, or Games Master Cartridge. Each requires an image `path` string. |
| `"rtc"`, `"orch90"`, `"ssc"` | Disto clock, Orchestra-90/CC, or Sound/Speech Cartridge. Each takes only `kind`. |
| `"cocomax"` | CoCo Max mouse pak for the CoCo 1 or 2. Takes only `kind`. |
| `"rs232"` | Deluxe RS-232 Pak. Optional `endpoint` table, described below. |
| `"mpi"` | Multi-Pak Interface. Requires `slots`. Only the machine port accepts this kind. |

For `"mpi"`, supply an array of exactly four tables in slot order. Each
needs its own `kind`. The integer `switch` selects slot 1 through 4 at
power-up and defaults to 4. The loader rejects a second RS-232 Pak
because both would answer at `$FF68`.

For `"rs232"`, omitting `endpoint` loops transmitted data back to the
receiver. If you supply the table, its string `kind` is required. Choose
`"loopback"`, `"pty"` (a Unix pseudo-terminal), or `"tcp"`. Only TCP uses
`listen`, a host and port string that defaults to `"127.0.0.1:6551"`.
For example, set `endpoint = { kind = "tcp" }` inside the RS-232 table.

## DriveWire and printing

| `[drivewire]` key | Type | Value and default |
|---|---|---|
| `enabled` | Boolean | `false` by default. Set to `true` to start DriveWire. The Games Master Cartridge also decodes `$FF41`, so remove it first, even from an MPI slot. |
| `hdbdos_mode` | Boolean | `false` by default. With `true`, each successive group of 630 sectors selects the next drive. |
| `disk0`, `disk1`, `disk2`, `disk3` | Path strings | Each defaults to no image. With DriveWire enabled, each supplied path must name a file at launch. |
| `shares` | Array of tables | Empty by default. Add one `[[drivewire.shares]]` per host folder. |
| `named_objects` | String | Omit to disable named objects. Otherwise supply a share name. |
| `printer` | Table | Defaults to printing off. |

The FD-502's `dos_rom` selects firmware. The server's `hdbdos_mode`
selects how it interprets a sector number. With flat addressing on,
sector 630 is sector 0 on DriveWire disk 1, regardless of the drive
byte in the request (`crates/coco-core/src/drivewire.rs`).

### `[[drivewire.shares]]`

Each entry requires a string `name` of 1–32 ASCII letters, digits,
hyphens, or underscores. You can define up to 16 shares. The loader
checks names even with DriveWire off. It ignores case for both
uniqueness and the `named_objects` lookup
(`crates/coco-core/src/drivewire/share.rs`).

The string `path` defaults to `""`. A blank path reserves the name but
serves no files. The string `access` defaults to `"read-only"`. Choose
`"read-write"` to let the guest change files in the folder.

### `[drivewire.printer]` and `[ports]`

| Key | Type | Value and default |
|---|---|---|
| `output` | String | `"off"` (default), `"folder"`, or `"printer-port"`. |
| `folder` | Path string | Defaults to `""`. Folder output needs a nonblank destination. |
| `format` | String | Folder jobs use `"text"` (default) or `"raw"`. |

With DriveWire enabled, `"printer-port"` requires `serial` in `[ports]`.
That optional string connects the built-in serial port to a DMP-105
(`"printer"`), a DMP-130 (`"dmp130"`), or a text file (`"file"`).
Omit it to leave the port disconnected. File capture starts a fresh
`printout.txt` in the machine's data directory on each launch.

## Input, picture, and usage

| `[ui]` key | Type | Choices or range | Default |
|---|---|---|---|
| `kb_mode` | String | `"positional"`, `"symbolic"` | `"positional"` |
| `joy_left`, `joy_right` | String per port | `"none"`, `"mouse"`, `"gamepad"`, `"keys"` | `"none"` |
| `hires_left`, `hires_right` | String per port | `"none"`, `"tandy"`, `"cocomax3"` (high-resolution interfaces for CoCo 3) | `"none"` |
| `tv_scanline` | Integer | 0–100% scanline strength | `35` |
| `tv_noise` | Integer | 0–100% RF noise | `5` |
| `tv_overscan` | Integer | 0–10% cropped from each edge | `5` |

The TV controls accept unsigned bytes (0–255). CoCoVM clamps each
percentage to the range above at launch and remembers the settings
when you switch to a monitor. The retired `aspect_correct` key drops
out on save.

The manager maintains both integers in `[stats]`. Each defaults to
zero. `runtime_secs` counts whole seconds powered on (unsigned 64-bit).
`starts` counts launches from power-off (unsigned 32-bit). Resuming
a suspended VM leaves the start count alone.

## Checking a hand edit

If the manager stops at startup, check the schema and required keys
first. One invalid definition fails the entire load. A misspelled
optional key can be harder to spot. For example, `diskO` with a capital
letter O draws a warning and survives a save, while drive 0 stays empty.
CoCoVM preserves unknown keys at the top level, directly inside each
section, and inside `[drivewire.printer]`.

You can trace those checks in `crates/coco-egui/src/machine_def/io.rs`
and `crates/coco-egui/src/machine_def.rs`. The field names and defaults
live in `crates/coco-egui/src/machine_def/` in `dto.rs`, `peripherals_dto.rs`,
`share_dto.rs`, and `printer_dto.rs`. For a definition that loads but
fails at power-on, check the media and controller together in
`crates/coco-egui/src/launch.rs`.
