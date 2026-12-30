# Appendix D. MCP Tool Reference

You can read a register while the CoCo runs. To change it, pause the VM with
`set_running` and pass `false` for `running`. The manager still lists that VM
as `running`. If you suspend it instead, you have to resume it before you can
write the register.

Use `tools/list` to get the schemas and `tools/call` to invoke a tool. The
groups follow [Chapter 24, *Driving the Machine from Outside: The MCP Server*](ch24-the-mcp-server.md). The catalog comes from
`crates/coco-egui/src/control/tool_defs.rs` and its modules in
`control/tool_defs/`. The handlers in `control/tools.rs`, `control/tools/`,
and `manager/control/dispatch.rs` determine when a call can run.

To try a call at a BASIC prompt, start with the session in
[Chapter 2, *A Tour of CoCoVM*](ch02-a-tour-of-cocovm.md). For the difference between a saved machine
and a running VM, see [Chapter 21, *The Virtual Machine Manager*](ch21-the-virtual-machine-manager.md).

## How to read the tables

A call shows the names of its JSON arguments. A trailing `?` means you can
omit that argument. For example, `peek(addr, len, physical?)` with arguments
`{"addr":1024,"len":2}` reads two bytes at `$0400`. Supply addresses as JSON
integers. Optional booleans default to `false` unless the entry gives another
default. Paths refer to files on the CoCoVM host.

Except for `list_vms` and the three calls that require `vm`, every tool
accepts an optional `vm` string. Give the manager's `slug`. Omit it when
exactly one VM has status `running`. With zero or several, name the target.

| Availability | When you can call the tool |
| --- | --- |
| Live | While the VM runs or is paused. You can also name a suspended VM whose window remains open. |
| Open | While the manager reports `running`, including a debugger pause. |
| Running | While emulation advances. |
| Paused | When the manager reports `running` and emulation is paused. |

The result column gives the fields of a successful `structuredContent` object
under protocol `2025-06-18`. These tools also return text, which earlier
clients can use. *Text* means a text reply alone. Check `isError` before
using a tool result. An invalid argument can also produce a JSON-RPC error
before the VM sees the request.

## Lifecycle

| Call | Availability and effect | Result |
| --- | --- | --- |
| `list_vms()` | Any time, including when every machine is off. | `vms` array |
| `start_vm(vm)` | Start a powered-off machine or resume a suspended one. A running VM stays as it is, even if paused. | Text |
| `stop_vm(vm)` | Power off a running or suspended VM. Discard its suspension checkpoint. Already off succeeds. | Text |
| `suspend_vm(vm)` | Save a running VM to disk and pause it. Already suspended succeeds. A powered-off machine needs `start_vm` first. | Text |

Both stop and suspend write modified floppies and tape back first. If a write
fails, `stop_vm` still powers off and reports the file and final status. A
failed write or checkpoint save during `suspend_vm` leaves the VM running.

Each member of `vms` gives `slug`, `name`, `status` (`running`, `suspended`,
or `powered_off`), `model`, `ram_kib`, `cpu`, and `cartridge`. The cartridge
object in the media section describes the current port when a live VM exists
and the saved definition otherwise. The optional `media` object gives arrays
of paths indexed by drive in `disks`, `vhds`, and `drivewire`, plus a single
`tape` path. Empty positions hold `null`. A powered-off machine reports what
it will mount at startup. A suspended machine with its window closed omits
`media`.

## Observation

| Call | Availability and effect | Result |
| --- | --- | --- |
| `screen_text()` | Live. Decode the current text display. | Screen |
| `screenshot(aspect_correct?, max_size?)` | Live. Set `aspect_correct` to `false` for the raw 640×240 frame. The default gives 640×480. A positive integer `max_size` in pixels caps the longer side and preserves the shape. | Base64 PNG image block and dimensions in text |
| `read_printer(clear?)` | Live. Read the newest 64 KiB of printer output. Set `clear` to `true` to clear the capture and truncation marker after taking the snapshot. | `text`, `truncated` |

A *screen* contains `lines`, an array of strings from top to bottom, and
`mode`, a video summary that includes the text buffer’s base address. When
CoCoVM can locate BASIC's next character, `cursor` gives zero-based `row` and
`col`. A graphics mode produces a one-line note. Use `screenshot` to see the
pixels.

Printer text includes output from `LLIST` and `PRINT #-2`. CoCoVM converts CR
LF and lone CR to LF and replaces invalid UTF-8. When `truncated` is true, the
printer has already discarded older bytes.

## Input and time

| Call | Availability and effect | Result |
| --- | --- | --- |
| `type_text(text)` | Running. Type up to 600 characters and wait for the queue to drain. Either `\r` or `\n` presses ENTER. | Text |
| `enter_basic(listing, new?)` | Running at a BASIC prompt. Type up to 8,192 characters, 249 per line. Set `new` to `true` to type `NEW` first and erase the current program. | `lines` typed, excluding blank lines and the initial `NEW`, and final `screen` |
| `press_keys(keys, hold_fields?)` | Running. Hold a nonempty array of keys together for 1–600 fields (default 2), then release them. | Text |
| `joystick(stick, x?, y?, button1?, button2?, release?)` | Open. Choose `left` or `right`. Axes run from 0 to 63, centered at 32. Buttons are booleans. Omitted controls keep their values. Set `release` to `true` to restore host control. | Text |
| `reset(hard?)` | Open. A soft reset is the default. Setting `hard` to `true` power-cycles the VM and clears RAM. | Text |
| `set_running(running)` | Open. Pass `false` to pause or `true` to resume. | Text |
| `wait(fields, fast_forward?)` | Running. Wait 1–3,600 video fields. A pause interrupts the wait. | Text |
| `wait_for_text(pattern, timeout_fields, regex?, fast_forward?)` | Open for an immediate match. Further waiting requires running emulation. Allow 1–3,600 fields and up to 1,024 pattern characters. | Matching screen |

Both typing tools check the entire input for unmappable keys before typing. At
the first BASIC error it detects after ENTER, `enter_basic` reports the
offending line and screen. Earlier lines remain in memory. An error that
appears later during `RUN` can escape that check. The 249-character limit
comes from measuring the CoCo 3 ROM. At about 0.1 second per character, a long
listing can take several minutes.

For a chord, give each key as a single CoCo character or a name such as
`SHIFT`, `ENTER`, or `BREAK`. Named keys are case-insensitive. They include
`SPACE`, `CLEAR`, `UP`, `DOWN`, `LEFT`, `RIGHT`, `ALT`, `CTRL`, `F1`, and
`F2`. Wait for one chord to finish before you send another.

The text matcher joins rows with line feeds and looks for a literal substring
unless you set `regex` to `true`. It checks the current screen first. A
timeout or a pause before a match returns the last screen with the error.
For example, BASIC may still show its old `OK` as you send `RUN`. If you
wait for `OK`, the call can return before the program prints anything.
Match a line the program itself produces.

Both waits and `run_until_break` accept `fast_forward` (default `false`).
Setting it to `true` drops audio and lets the VM run as fast as the host
allows for the duration of the call. Only one call per VM can do this at a
time. At 60 fields per second, 3,600 fields still represent a minute on the
CoCo.

## Memory and programs

| Call | Availability and effect | Result |
| --- | --- | --- |
| `peek(addr, len, physical?)` | Live. Read 1–4,096 bytes without side effects. | `addr`, `physical`, `bytes` as an array of integers |
| `poke(addr, bytes, physical?)` | Open. Write up to 4,096 integers in the range 0–255. Logical writes have bus side effects. | Text |
| `load_binary(path or bytes, address?, exec?)` | Open. Supply exactly one host `path` or Base64 string `bytes`. Set `exec` to `true` to jump after loading. | Text |

A logical access follows the CPU map and wraps from `$FFFF` to `$0000`. With
`physical` set to `true`, `addr` counts from byte zero of RAM. The schema
allows offsets through `$1FFFFF`. The entire transfer must fit in the RAM
installed in this VM.

For `load_binary`, giving a 16-bit `address` selects raw input and makes that
address the entry point. Omit it for a Disk Extended Color BASIC (DECB) binary
with its own execution address. CoCoVM validates the whole DECB file before
writing, then applies segments in file order. Later segments win where they
overlap. Both formats use logical writes and wrap at `$FFFF`. If you load with
`exec` set to `true` while paused, you can inspect the new PC before you
resume.

## Media

All media calls work while the VM runs or is paused and return text. Use
absolute host paths for images. Drive numbers start at zero. Floppy and VHD
drives take 0 or 1, and DriveWire takes 0 through 3.

| Call | Effect |
| --- | --- |
| `insert_disk(drive, path)` | Mount a floppy image in the FD-502. |
| `eject_disk(drive)` | Empty the floppy drive. |
| `insert_tape(path)` | Mount a `.cas` file or decode a `.wav` file and start at the beginning. |
| `eject_tape()` | Save any recording to its `.cas` file and unload the tape. As with replacement, a failed save leaves the old tape in place. |
| `rewind_tape()` | End recording and return to the start. Requires a mounted tape. |
| `insert_vhd(drive, path)` | Mount a virtual hard disk. Writes go directly to the file. |
| `eject_vhd(drive)` | Unmount the virtual hard disk. |
| `insert_drivewire_disk(drive, path)` | Mount an image for direct writes. Another running VM cannot share it. |
| `eject_drivewire_disk(drive)` | Unmount the DriveWire image. Both DriveWire calls require DriveWire enabled. |

### Cartridges and the Multi-Pak

These calls also work while running or paused and return text. Inserting or
removing a cartridge power-cycles the VM. The change lasts for the session.
You can check the result in `list_vms`, even after an error.

| Call | Effect |
| --- | --- |
| `insert_cartridge(cartridge, slot?)` | Install the object below in the port. Give `slot` (1–4) to replace one occupant of an installed Multi-Pak. |
| `remove_cartridge(slot?)` | Empty one slot (1–4). Omit `slot` to remove the whole port assembly. |
| `set_mpi_switch(slot)` | Select front-panel position 1–4 on a Multi-Pak. If software has selected a slot through `$FF7F` since reset, the switch takes effect at the next reset. |

The `cartridge` object uses the same `kind` tags you see in `list_vms`.

| `kind` | Other properties |
| --- | --- |
| `none`, `empty` | Use `none` for a vacant port and `empty` for a vacant slot. |
| `fd502` | Optional `dos_rom` selects `disk_basic` (default) or `hdb_dos_dw3`. |
| `rompak`, `banked_rompak`, `gmc` | Give the ROM `path`. Relative paths resolve against the VM folder. |
| `rs232` | `endpoint` defaults to loopback. Its `kind` is `loopback`, `tcp` (optional `listen` address), or `pty` on Unix. |
| `rtc`, `orch90`, `ssc`, `cocomax` | The tag selects the device. |
| `mpi` | Give exactly four `slots` in order, each with its own `kind`. Only the port accepts `mpi`. The optional `switch` defaults to slot 4. |

If saving a departing FD-502's modified disks fails, the old hardware stays in
place. Once removal succeeds, an unreadable replacement ROM leaves the port or
slot empty. If the RS-232 Pak cannot open its TCP listener, it falls back to
loopback and reports an error.

## State

Both calls work while running or paused and return text. Choose either a host
`path` to a `.ccstate` file or a `slot` from 1 through 5. All VM windows share
the quick slots.

| Call | Effect |
| --- | --- |
| `save_state(path or slot)` | Write dirty media back first. A write failure aborts the save. |
| `load_state(path or slot)` | Replace the target VM's state with the saved state. |

## Debugger

You can set a breakpoint while a program runs, then use `run_until_break` to
leave the VM paused for `step`. The debugger window and the tools share the
same stops. The addresses here are 16-bit CPU addresses.

### Registers and instructions

A *register snapshot* contains `cpu`, `pc`, `a`, `b`, `d`, `x`, `y`, `u`, `s`,
`dp`, `cc`, `flags`, `state`, and `cycles` since reset. CPU `state` reports
`running`, `syncing`, or `waiting`. The CPU can be waiting for an interrupt
while the VM continues to run. An *instruction* contains `addr`, a `bytes`
array, `mnemonic`, and `operand`.

| Call | Availability and effect | Result |
| --- | --- | --- |
| `get_registers()` | Live. Sample the MC6809 between fields. | Register snapshot |
| `set_registers(…)` | Paused. Supply at least one write from the list below. | Updated register snapshot |
| `step(count?)` | Paused. Execute 1–10,000 instructions (default 1), ignoring breakpoints. Each idle cycle during SYNC or CWAI counts as a step. | `executed`, `registers`, `next` instruction |
| `disassemble(addr?, count?)` | Live. Decode 1–256 instructions (default 16) from `addr` or the current PC. The listing wraps past `$FFFF`. | `lines` array of instructions |

Give each register as a separate argument to `set_registers`. The fields `a`,
`b`, `dp`, and `cc` take bytes. The words `pc`, `d`, `x`, `y`, `u`, and `s`
take 0–65,535. Giving `d` excludes both `a` and `b` in that call. The `flags`
object accepts booleans named `e`, `f`, `h`, `i`, `n`, `z`, `v`, and `c`.
CoCoVM applies them after `cc`. For example, `{"cc":0,"flags":{"z":true}}`
leaves only Z set. A cartridge that holds the CPU halted can make `executed`
smaller than the requested count.

### Breakpoints and watchpoints

All five calls below work on a live VM. Each returns the complete
`breakpoints` and `watchpoints` arrays. Each breakpoint gives `addr`,
`enabled`, and `hits`. A watchpoint adds `len`, `read`, and `write`. CoCoVM
groups consecutive addresses with the same settings and counts stops across
the range.

| Call | Effect |
| --- | --- |
| `list_breakpoints()` | Read both arrays, including disabled entries. |
| `set_breakpoint(addr, enabled?)` | Stop before the instruction at `addr`. Setting `enabled` to `false` disables the stop. The default is `true`. Updating it preserves its hit count. |
| `clear_breakpoint(addr or all)` | Remove an existing breakpoint at `addr` or give `all: true` to clear all breakpoints. |
| `set_watchpoint(addr, len?, access?)` | Stop after the instruction that accesses the range. Choose `write` (default), `read`, or `read_write`. Reads include instruction fetches. |
| `clear_watchpoint(addr, len?)` or `clear_watchpoint(all)` | Clear a watched range or pass `true` for `all` to clear every watchpoint. An unwatched range fails. |

Watch ranges start at `addr` and cover 1–4,096 addresses (default 1). The
range must end at or below `$FFFF`. Setting a watch again enables the
addresses and replaces their access settings.

### Running and tracing

`run_until_break(max_fields?, max_instructions?, fast_forward?)` works while
running or paused. It resumes execution, runs past a breakpoint at the
starting PC, and leaves the VM paused on return. Allow 1–3,600 fields (default
600) and optionally 1–100,000,000 instructions. A cycle spent halted by a
cartridge counts toward the instruction limit.

Read `reason`, `registers`, and `next` in the reply. A `breakpoint` stop adds
`addr`. A `watchpoint` stop adds both `addr` and `access` (`read` or `write`).
The other reasons are `instruction_limit`, `field_limit`, and `paused`. For a
watchpoint, `next` describes the instruction *after* the one that touched
memory. To find the writer, turn on tracing before the run and look at the
last entry.

| Call | Availability and effect | Result |
| --- | --- | --- |
| `set_trace(enabled, clear?)` | Live. Turn tracing on or off. Tracing starts off. Set `clear` to `true` to empty the ring first. | Text |
| `get_trace(count?)` | Live. Fetch the last 1–1,024 entries (default 64), oldest first. | `enabled`, `entries` |

Each entry records `pc`, `a`, `b`, `x`, `y`, `u`, `s`, `dp`, and `cc`
immediately before the instruction executes.

## Screen resources

`resources/list` advertises both screens for every saved machine.
`resources/templates/list` uses `{slug}` for the variable part. Substitute the
slug from `list_vms` and pass the URI to `resources/read`. Each read requires
a live VM and returns one item in `contents` with `uri`, `mimeType`, and the
payload below.

| URI | MIME type | Payload |
| --- | --- | --- |
| `cocovm://vm/<slug>/screen.txt` | `text/plain` | `text` holds the decoded rows joined by line feeds. |
| `cocovm://vm/<slug>/screen.png` | `image/png` | `blob` holds the default 4:3 screenshot in Base64. |

An unknown slug or an unrecognized screen URI gives a resource lookup error. A
powered-off VM or a suspended VM with a closed window needs `start_vm` before
you can read it. Each read takes a fresh snapshot. To catch a prompt as it
appears, use `wait_for_text` and keep the screen it returns. A later resource
read may already show another line.
