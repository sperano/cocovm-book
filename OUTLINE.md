# Outline

The plan for *Emulating the Color Computer*, chapter by chapter. The table
of contents the book renders is `src/SUMMARY.md`; this document is the
reasoning behind it: what each chapter is for, which sections it has, which
figures and listings it needs, where its facts come from, and how long it
should be.

**Working title.** *Emulating the Color Computer*. **Subtitle.** *Inside
CoCoVM: how the Tandy Color Computer works, chip by chip, and how to build a
virtual machine for it in Rust.* Alternatives considered: *The CoCoVM Book*;
*Building a Color Computer Emulator in Rust*; *From Crystal to Prompt: The
Tandy Color Computer, Emulated*.

**Audience.** Programmers, professional or hobbyist, who want to understand
how the CoCo works and how an emulator for it is built. No 6809, hardware
or Rust background is assumed; the ability to read code is.

**The promise.** Finish the book and you can read the CoCo 3 Service Manual
without fear, read CoCoVM's source without a guide, and start an emulator
of your own with a design you have seen survive contact with real ROMs.

**Size.** 388 pages planned, against a floor of 300. The per-chapter
budgets below are estimates at an O'Reilly-style page of roughly 400 words
of prose, 45 lines of code, or two and a half figures. `just stats` reports
how the written chapters compare.

**Source of truth.** CoCoVM at commit `c0d4ca7`, see
`CLAUDE.md` for the full hash and the rules it implies. Line counts quoted
below are from that commit and are there to size the work, not to appear
in the text.

## How to read this outline

Each chapter entry has:

- a metadata line: the planned file name and the page budget
  (`**Planned:** N pages`, which `tools/bookctl.py` parses);
- an abstract: the chapter's job in the book, in one paragraph;
- **Sections**, in order, each with the point it must land;
- **Figures and screenshots**, numbered per chapter in the order they will
  appear;
- **Listings drawn from**, the emulator files the excerpts come from;
- **Sources to verify against**, the code comments, tests and documents
  that back the chapter's claims;
- for some chapters, **Try it**, a short exercise the reader can do in the
  emulator.

Chapter headings use the fixed form `### N. Title`, `### Preface`,
`### Afterword: ...`, `### Appendix A. ...` and `### Glossary`, and their
titles match `src/SUMMARY.md` exactly; `just check` enforces both.

Every chapter follows the rhythm in `STYLE.md`: an observable opening, the
hardware, the software's view, the emulation, verification, a closing.

## Front matter

### Preface

**File:** `src/preface.md` · **Planned:** 6 pages

Why the book exists and who it is for. Written in the author's voice. Sets
the two-strand structure (the machine and the program), the reading paths,
the conventions, the pinned revision and the licensing of the code, and
thanks the projects whose work CoCoVM reuses or measured itself against.

**Sections**

1. Opening: the machine and the program, inseparable.
2. Who Should Read This Book.
3. What You Will Learn; What This Book Is Not.
4. How This Book Is Organized, with three reading paths.
5. Conventions Used in This Book.
6. Using the Code: licenses, the pinned commit, ROMs and copyright.
7. Acknowledgments.

**Sources to verify against:** `README.md`, `NOTICE.md`, `Cargo.toml` and
`CHANGELOG.md` of the emulator.

## Part I: Orientation

Three chapters that give the reader the machine, the tool and the design,
in that order, so that every later chapter has something to point at.

### 1. Meet the Color Computer

**File:** `src/ch01-meet-the-color-computer.md` · **Planned:** 12 pages

The Color Computer family as a piece of engineering history: what Motorola
and Tandy were trying to build in 1980, how the CoCo 1, 2 and 3 differ, what
software ran on them, and why they still reward study. Ends by placing
CoCoVM among the existing emulators and defining what "accurate" means for
the rest of the book.

**Sections**

1. A computer from Fort Worth: the 1980 launch, the Motorola 6809E and the
   "cost-reduced" companion chips (MC6883 SAM, MC6847 VDG, two MC6821 PIAs),
   the 1983 CoCo 2, the 1986 CoCo 3 with the GIME, the end of the line in
   1991. One timeline figure, no more than two pages of narrative.
2. What is inside: the CoCo 1/2 block diagram (CPU, SAM, VDG, PIAs, ROM,
   RAM, cartridge port, cassette and joystick ports) and the CoCo 3 block
   diagram (the GIME replacing the SAM and VDG, 128K to 512K of RAM and
   beyond, RGB output). The reader meets every chip the book will model.
3. The clocks: a 28.636 MHz crystal, a 0.895 MHz processor, a 3.58 MHz
   color subcarrier, 60 fields per second. Why a television set dictated
   the machine's pace.
4. The software: Color BASIC, Extended Color BASIC, Disk BASIC, Super
   Extended Color BASIC; OS-9 and NitrOS-9; cartridges, tapes, floppies,
   hard disks and DriveWire. Where each lives in memory.
5. Why emulate, and the other emulators: VCC and OVCC, XRoar, MAME, Clock
   Signal, JS Mocha, and the DOS and classic Mac OS emulators before them.
   CoCoVM's reasons to exist, from its README: a cycle-counted 6809 machine
   in Rust, a friendly manager, and an experiment in building with AI
   agents.
6. What "accurate" means here: instruction-level, cycle-counted,
   scanline-stepped; verified against manuals, real ROMs and trace
   comparisons; honest about known gaps.

**Figures and screenshots**

- 1-1. Timeline of the Color Computer line, 1980–1991.
- 1-2. CoCo 1/2 block diagram.
- 1-3. CoCo 3 block diagram.
- 1-4. The clock tree: crystal, dividers, CPU and video clocks.
- 1-5. Memory maps of the CoCo 1/2 and CoCo 3 at power-on (ROMs, RAM, I/O
  page).
- 1-6. Screenshot: a CoCo 3 at the Extended Color BASIC prompt (the
  emulator's README has one).

**Listings drawn from:** none; this chapter has no code.

**Sources to verify against:** the emulator's `README.md` (features, the
list of other emulators, the project's purpose) and `DESIGN.md`; the
dates and model facts are public history and the chapter cites a
secondary source for each (Appendix E).

### 2. A Tour of CoCoVM

**File:** `src/ch02-a-tour-of-cocovm.md` · **Planned:** 14 pages

Hands on the emulator before any theory: install it, let it fetch its
assets, start the starter machines, type BASIC, load a tape and a disk, swap
displays, suspend and resume, and let an AI agent type a program through
MCP. Everything the reader sees here gets explained later, and the chapter
says where.

**Sections**

1. Installing on macOS, Linux and Windows; building from source in two
   commands (from `BUILD.md`).
2. First launch: the asset download dialog and what it fetches (ROMs,
   cartridges, images); where files land (`~/.config/cocovm`,
   `~/.local/share/cocovm`, `%APPDATA%\spe\cocovm`).
3. The manager: the machine list, the detail pane, the status labels
   (Powered Off, Running, Suspended), the welcome pane.
4. Your first session: starting the CoCo 3 starter machine, the BASIC
   prompt, positional versus symbolic keyboard mode (F12), the key layout
   window (F10), typing and pasting a program.
5. Media: a tape (`CLOAD`, `CSAVE`), a floppy (`DIR`, `LOADM`), a cartridge,
   the status bar's activity icons.
6. Displays: RGB monitor, composite monitor, color TV, black-and-white TV;
   what changes and what does not.
7. Pause, suspend, resume, quick states; closing a window and quitting with
   a running machine.
8. Templates: the New Machine dialog, the built-in templates (Disk BASIC,
   HDB-DOS over DriveWire, NitrOS-9 Ease of Use), booting NitrOS-9 with
   `DOS`, Save as Template.
9. A first look at automation: registering the MCP endpoint with Claude
   Code and asking for a BASIC program, with the transcript.
10. Where to go from here: a map from each thing seen to the chapter that
    explains it.

**Figures and screenshots**

- 2-1. Screenshot: the first-run asset dialog with its progress bar.
- 2-2. Screenshot: the manager with the two starter machines selected and
  the detail pane.
- 2-3. Screenshot: the BASIC prompt in a VM window with toolbar and status
  bar.
- 2-4. Screenshot: the F10 key layout window in positional mode.
- 2-5. Screenshot: the same screen on RGB, color TV and black-and-white TV,
  side by side.
- 2-6. Screenshot: the New Machine dialog listing templates.
- 2-7. Screenshot: NitrOS-9 Ease of Use booted on a CoCo 3.
- 2-8. Screenshot: the quit dialog offering Suspend and close or Shut down
  per machine.
- 2-9. Screenshot: a suspended VM window with its dimmed scrim.

**Listings drawn from:** `BUILD.md`; `README.md` (the `claude mcp add`
command); a short BASIC program.

**Sources to verify against:** `README.md`, `BUILD.md`,
`crates/coco-egui/src/paths.rs`, `crates/coco-egui/src/manager/presets.rs`,
`crates/coco-egui/src/manager/templates/seed.rs`, the wiki page on quit and
suspend behavior in the private notes.

**Try it:** type the ten-line BASIC program from the chapter, save it to a
tape file, power the machine off and on, and load it back.

### 3. The Shape of an Emulator

**File:** `src/ch03-the-shape-of-an-emulator.md` · **Planned:** 12 pages

The architecture in one sitting: what an emulator does, how CoCoVM splits
into crates, the two abstractions the whole design hangs on, how time is
kept, why every struct is serializable, and how to find your way around the
repository. The chapter the reader comes back to when lost.

**Sections**

1. What an emulator is: a program that implements the behavior of hardware
   closely enough that the original software cannot tell. Levels of
   fidelity (instruction, cycle, pixel, analog) and where CoCoVM sits.
2. Five crates: `mc6809`, `tms7000`, `coco-core`, `coco-egui`,
   `test-assets`; what each may depend on, and why the CPU cores are
   permissively licensed while the machine is GPL (`NOTICE.md`).
3. The headless core: boot a ROM and assert on the framebuffer with no
   window; why this shapes everything downstream (tests, MCP, perf).
4. The two load-bearing abstractions: the `Bus` trait with its `&mut`
   reads, and the CPU-is-one-field, bus-is-everything-else split that
   satisfies the borrow checker without `Rc<RefCell<>>` (`DESIGN.md` §2).
5. Time: the scanline-driven loop in one page (fields, lines, cycle
   budgets), and the three places time is kept (core cycles, host clock,
   audio samples). Chapter 8 goes deep.
6. State: `#[derive(Serialize, Deserialize)]` from the first day; what is
   skipped and rebuilt on restore. Chapter 22 goes deep.
7. The repository tour: directories, the `_test.rs` convention, the
   integration tests, the examples and tools, the performance results.
8. Running the tests, and what skips without the asset bundle.
9. How this book reads code: the pinned commit, listing captions, line
   references.

**Figures and screenshots**

- 3-1. The crates and their dependencies (`src/images/fig-03-01-crates.svg`,
  already drawn).
- 3-2. The `Machine`: CPU beside the bus, the bus owning every device.
- 3-3. One field, top to bottom: lines, CPU budget per line, end-of-line
  work, render, audio flush.
- 3-4. The repository map.

**Listings drawn from:** `crates/mc6809/src/lib.rs` (the `Bus` trait),
`crates/coco-core/src/machine.rs` (the `Machine` struct and `step` shape),
`crates/coco-core/src/lib.rs` (the module list), `DESIGN.md` §2b.

**Sources to verify against:** `DESIGN.md`, `README.md` ("Develop
CoCoVM"), `Cargo.toml` (dev profile optimization levels), `NOTICE.md`.

## Part II: The Processor

The 6809 first, because nothing is visible without it, and because its
design explains much of what follows: two stacks, a direct page, position
independence, and a vector table at the top of memory.

### 4. The MC6809 Programmer's Model

**File:** `src/ch04-the-mc6809-programmers-model.md` · **Planned:** 16 pages

What a programmer, and therefore an emulator, needs to know about the 6809:
registers, flags, addressing modes down to the indexed postbyte, the
instruction families, the two prefix pages, stacks and transfers, and the
interrupt system including CWAI and SYNC. Taught with the CoCo 3 ROM's own
cold-start code as the running example.

**Sections**

1. Why the 6809 is admired: orthogonality, two stack pointers, the direct
   page register, position-independent code, `MUL`, a 16-bit accumulator
   made of two 8-bit ones.
2. Registers: A, B and D; X, Y, U, S; PC; DP; CC with E, F, H, I, N, Z, V,
   C and what each means for a branch.
3. Addressing modes: inherent, immediate, direct, extended, relative, and
   indexed. The indexed postbyte decoded bit by bit: 5-bit offsets,
   auto-increment and decrement, accumulator offsets, 8- and 16-bit
   offsets, PC-relative, extended indirect, and the indirect bit.
4. The instruction set by family: loads and stores, 8- and 16-bit
   arithmetic, logic and bit tests, read-modify-write, branches, control
   transfer, and the `$10` and `$11` prefix pages.
5. Stacks: `PSHS`, `PULS`, `PSHU`, `PULU` and the register mask's fixed
   order; `TFR` and `EXG` and the mixed-width rules.
6. Interrupts: NMI, IRQ, FIRQ, SWI, SWI2, SWI3 and their vectors at
   `$FFF2`–`$FFFE`; the full frame versus FIRQ's short frame and the E flag;
   `RTI`; `CWAI` and `SYNC`.
7. Cycles: why instruction timings matter for an emulator even before
   cycle exactness; reading a cycle table.
8. A worked example: disassembling the first forty instructions after
   reset at `$8C1B` and following them to the first I/O write.

**Figures and screenshots**

- 4-1. The register set.
- 4-2. The condition code register, bit by bit.
- 4-3. The indexed postbyte and its sub-modes (a table drawn as a figure).
- 4-4. The interrupt stack frames: full and FIRQ.
- 4-5. The vector table at the top of memory.

**Listings drawn from:** disassembly produced by the `mc6809` crate's
`disasm` module; `crates/mc6809/src/lib.rs` (the `cc` constants).

**Sources to verify against:** `crates/mc6809/src/lib.rs` (doc comments and
constants), `crates/mc6809/tests/*`, `crates/mc6809/diagrams.md`; the
MC6809 programming manual through the code comments that cite it (the
NMI arming rule cites §1.11.10.1).

### 5. Building the CPU Core

**File:** `src/ch05-building-the-cpu-core.md` · **Planned:** 16 pages

The `mc6809` crate line by line where it matters: how the dispatch is
organized, how one function handles every indexed sub-mode, how a nibble
table covers the read-modify-write group including the undocumented
aliases, how interrupts share one entry path, and how cycles are counted.
The reader leaves able to write a CPU core of their own.

**Sections**

1. Goals: bus-generic, dependency-light, `#![forbid(unsafe_code)]`,
   optional serde; a `FlatBus` for tests. The public API: `step`, `reset`,
   `irq`, `firq`, `nmi`, `load_s`.
2. The dispatch: one `match` as the authoritative opcode map, split into
   families (`exec_control_transfer`, `exec_alu8`, `exec_indexed`,
   `exec_rmw`, and so on); why the JMP arms must come before the RMW range.
3. The prefix pages: `exec_page10` and `exec_page11`, one extra cycle each.
4. Effective addresses: `ea_indexed`, `ea_indexed_offset5`,
   `ea_indexed_full`, `ea_indexed_submode`; the indirect bit adds three
   cycles; writeback through `set_index_reg` and why S goes through
   `load_s`.
5. Read-modify-write with a nibble table: `rmw_apply` and the measured
   hardware aliases (`$x1` NEG, `$x2` XNC, `$x5` LSR, `$xB` XDEC, `$xE`
   XCLR on A and B).
6. Stacks and transfers in hardware order; `TFR` widening rules
   (`$FFxx` for A and B, duplicated byte for CC and DP); `EXG` reads both
   before writing either.
7. Interrupts through one door: `enter_interrupt` with its I, F and E
   flags; FIRQ's `PC_CC_MASK`; CWAI's pre-stacked frame and the
   `state != Waiting` guard; SYNC's wake on a masked interrupt; `nmi_armed`
   and the paths that arm it.
8. Counting cycles: per-opcode constants, the idle cycle while halted, the
   19/10/4/1 entry costs and where they come from (MAME's `base6x09.lst`).
9. The disassembler as a mirror: table-driven, never desynchronizes from
   `step`, never reads speculatively, so it is safe on a live bus.

**Figures and screenshots**

- 5-1. `step` as a flowchart (adapted from `crates/mc6809/diagrams.md`).
- 5-2. `ea_indexed` as a flowchart (same source).
- 5-3. Interrupt delivery as a flowchart (same source).
- 5-4. The PSH/PUL transfer order.

**Listings drawn from:** `crates/mc6809/src/exec.rs` (the `match`, pages
10 and 11, `EXG`), `crates/mc6809/src/addressing.rs` (`ea_indexed_submode`),
`crates/mc6809/src/alu.rs` (`rmw_apply`), `crates/mc6809/src/stack.rs`
(`psh`), `crates/mc6809/src/lib.rs` (`enter_interrupt`, `nmi_armed`,
`load_s`), `crates/mc6809/src/disasm.rs`.

**Sources to verify against:** the same files' doc comments;
`crates/mc6809/tests/rmw_undocumented.rs`, `tests/interrupts.rs`,
`tests/indexed.rs`, `tests/stack.rs`; `crates/mc6809/src/lib_test.rs`.

### 6. Trusting the CPU

**File:** `src/ch06-trusting-the-cpu.md` · **Planned:** 10 pages

There is no per-instruction conformance suite for the 6809, so how do you
know your core is right? The chapter walks through the layers CoCoVM uses:
hand-written tests per family with cycle assertions, the disassembler as a
cross-check, a walk through the real ROM that must never land
mid-instruction, and trace comparison against MAME and XRoar from the same
reset vector. Closes with the first-divergence method as a story.

**Sections**

1. The missing suite: what SingleStepTests gives other CPUs and why the
   6800 family has nothing like it (`DESIGN.md` §5).
2. Family tests with cycle counts: what `tests/alu.rs`, `branches.rs`,
   `indexed.rs`, `interrupts.rs`, `stack.rs`, `wide.rs` each pin down.
3. The disassembler as an oracle: lengths must agree with `step`; the
   ROM-walk test over `coco3.rom`.
4. Trace diffs: the trace line format shared by `examples/trace.rs`, the
   debugger's export and `tools/tracediff.py`; aligning streams that start
   at different places; grouping divergences by the PC that produced them so
   interrupt noise collapses.
5. Producing the reference trace from MAME (the debugscript in
   `tracediff.py`'s docstring) and from XRoar.
6. Exerciser programs as a third leg: what a self-checking 6809 program can
   and cannot tell you.
7. A divergence, start to finish: a worked example of reading the first
   mismatching line and finding the cause.

**Figures and screenshots**

- 6-1. The three legs of CPU verification.
- 6-2. A trace diff, annotated: the first divergence and the grouping.

**Listings drawn from:** `crates/mc6809/tests/disasm/rom_and_scan.rs`,
`crates/coco-core/examples/trace.rs`, `tools/tracediff.py` (the alignment
and grouping functions), `crates/coco-core/src/debug.rs`
(`TraceEntry::format`).

**Sources to verify against:** `DESIGN.md` §5, `crates/mc6809/src/lib.rs`
header, `tools/tracediff.py`, `.claude/agents/trace-debug.md` (for the
method as practiced).

## Part III: Memory, Time, and Glue

The chips that make a processor into a computer: the address decoders, the
clock and interrupt plumbing, and the PIAs.

### 7. The Address Space: SAM and the GIME MMU

**File:** `src/ch07-the-address-space.md` · **Planned:** 18 pages

How a 16-bit processor addresses 64K on the CoCo 1 and 2, and up to two
megabytes on the CoCo 3. The SAM's strobe registers and the GIME's two task
maps, the ROM modes, the page that never moves, the vectors that are always
internal, and the I/O page in full. Then the `SystemBus` that decodes it
all with one branch at the top.

**Sections**

1. The 64K problem and the two answers: a memory controller with strobe
   bits (SAM) and a block-mapping MMU (GIME).
2. CoCo 1/2: the MC6883 SAM. The 16 strobe pairs at `$FFC0`–`$FFDF`
   (V0–V2, F0–F6, P1, R0–R1, M0–M1, TY); memory sizes from 4K to 64K and
   what happens past the end; the ROM layout (Extended BASIC at `$8000`,
   Color BASIC at `$A000`, cartridge at `$C000`); the all-RAM map (TY=1) and
   the page bit (P1). The `SAMTarget` decode.
3. CoCo 3: the GIME MMU. INIT0 and INIT1; two tasks of eight 8K slots at
   `$FFA0`–`$FFAF`; the translation `block << 13 | offset`; the map when
   the MMU is disabled; 128K, 512K and 2 MB and how `phys()` masks smaller
   machines into their top blocks.
4. Write eight bits, read six: the MMU register asymmetry and why a 2 MB
   machine works anyway.
5. ROM modes: MC0 and MC1 (16K internal plus 16K cartridge, 32K internal,
   32K cartridge); MC3 and the constant `$FE00` page at physical `$7FE00`;
   the hardwired `$FFE0`–`$FFFF` vectors and the measurement that settled
   where they come from; the SAM TY bit under the GIME.
6. The I/O page, `$FF00`–`$FFFF`, in one table: PIA mirrors, the SCS
   window and its MC2 gate, the Becker port intercept, the MPI register,
   the VHD window, GIME registers, MMU, palette, SAM strobes. Open bus is
   `$FF`; a closed MC2 gate reads zero.
7. Implementing it: `SystemBus` with one `variant` branch into two concrete
   decode paths; the order of checks on the CoCo 3; writes that always
   reach RAM beneath ROM; `peek` as the side-effect-free twin.
8. Verifying: `tests/bus_map.rs`, `tests/sam.rs`, and the known gaps
   (M0:M1 decode on CoCo 1/2, the address-dependent R0 speed bit).

**Figures and screenshots**

- 7-1. The CoCo 1/2 memory map with the SAM strobes that change it.
- 7-2. The GIME MMU: task register, slot, block, physical address.
- 7-3. The ROM modes as four pictures of the `$8000`–`$FFFF` window.
- 7-4. The I/O page map.
- 7-5. `SystemBus::read` as a decision tree.

**Listings drawn from:** `crates/coco-core/src/sam.rs` (`SAM::map`,
`write_strobe`), `crates/coco-core/src/gime.rs` (`translate`),
`crates/coco-core/src/bus.rs` (the `Bus` impl, `phys`, `is_rom_window`,
`rom_read`), `crates/coco-core/src/bus/io.rs` (the MMU register write and
masked read), `crates/coco-core/src/bus/regs.rs`,
`crates/coco-core/src/bus/sam_path.rs`.

**Sources to verify against:** `DESIGN.md` §3, `tests/bus_map.rs`
(`mmu_register_write_8_read_low_6`), `tests/sam.rs`, the code comments
citing MAME `coco3.cpp`, William Astle's `$FFE0` finding and Sock Master's
GIME reference.

### 8. Keeping Time: Clocks, Scanlines, and Interrupts

**File:** `src/ch08-keeping-time.md` · **Planned:** 14 pages

Everything in the machine marches to the video beam. The chapter derives
the CPU clock from the crystal, counts cycles per scanline and lines per
field, shows where the field sync falls on each model, and then follows the
run loop that steps the CPU within line budgets, fires horizontal and
vertical interrupts through the PIAs and the GIME, ticks the GIME timer,
and renders. The resumable scheduler that makes a debugger possible is the
centerpiece.

**Sections**

1. The clock tree: 28.636363 MHz divided by 32 gives 894,886 Hz; the
   high-speed poke doubles it; 3.58 MHz for color; 15.7 kHz per line;
   59.94 fields per second on NTSC, 50 on PAL.
2. Field geometry: 262 lines on NTSC, 312 on PAL; cycles per line as a
   computed budget (about 57 at normal speed); where the field sync edges
   fall and why the CoCo 1/2 and CoCo 3 differ; the PAL edges marked
   unverified.
3. The run loop: `step_instruction` and `StepEvent`; the line budget
   sampled once per line so a speed poke takes effect on the next; the
   end-of-line sequence (hsync, field-sync edges, render, audio flush,
   timer tick, line increment, field render). `run_field` as a one-liner.
4. Why resumable: hoisting the line counters into the machine so the
   debugger can stop between any two instructions.
5. Interrupt plumbing: hsync pulses PIA0 CA1, field sync drives PIA0 CB1;
   the wired-OR of PIA and GIME outputs on the IRQ and FIRQ lines; the GIME
   latches, enables and clear-on-read; EI0 from the cartridge, EI1 from
   the keyboard; what the ROM actually uses at the BASIC prompt (the PIA
   path, IEN and FEN clear).
6. The GIME timer: twelve bits, two clock sources (3.58 MHz or one tick per
   scanline), the reload offset, the "70 ns" error in a popular reference,
   blink driven by the timer.
7. HALT* and the order of events: a cartridge holding the bus, the first
   instruction after release running before a pending interrupt, and the
   FD-502 sector byte this protects.
8. The speed pokes: `POKE 65495,0` and `POKE 65497,0`, what they change on
   each model, and the test that checks the ratio.
9. Pacing on the host, in brief: the field-debt accumulator, with a pointer
   to Chapter 20.

**Figures and screenshots**

- 8-1. The clock tree.
- 8-2. One NTSC field with the active area and the sync edges per model.
- 8-3. The run loop as a state diagram: line budget, end of line, field.
- 8-4. Interrupt sources and their paths to IRQ and FIRQ.
- 8-5. The GIME timer's two clocks.

**Listings drawn from:** `crates/coco-core/src/machine.rs` (`CPU_HZ`,
the timer constants, `Machine` fields), `crates/coco-core/src/machine/run.rs`
(`step_instruction`, `end_of_line`, `cycles_per_field_at`),
`crates/coco-core/src/bus/sync.rs` (`hsync`, `fs_falling`, `irq_asserted`),
`crates/coco-core/src/gime.rs` (`raise`, `read_irq_status`, `tick_timer`),
`crates/coco-core/src/config.rs` (`VideoStandard`).

**Sources to verify against:** `DESIGN.md` §4 and its 2026-07 note,
`tests/speed.rs`, `tests/halt.rs`, `tests/gime_irq.rs`,
`tests/scanline_split.rs`, `tests/step_fidelity.rs`; the code comments
citing MAME `gime.cpp` for the timer clock.

### 9. The PIAs: Keyboard, Joysticks, and the Lines Between

**File:** `src/ch09-the-pias.md` · **Planned:** 14 pages

Two MC6821 Peripheral Interface Adapters connect almost everything the user
touches. The chapter models the PIA itself, then the keyboard matrix the
CPU scans through it, the joysticks it reads with a comparator and a
six-bit DAC, and the high-resolution joystick interfaces that turn a pot
into a delay. It is also where the emulator learns to press a key the way
software expects.

**Sections**

1. The MC6821: data registers, data direction registers, control
   registers; CA1/CB1 edge detection and flags; CA2/CB2 as outputs; the
   read that clears a flag, and why `Bus::read` takes `&mut self`. What
   CoCoVM leaves out (handshake and pulse modes).
2. PIA0 and PIA1 on the CoCo: every pin and what it is wired to.
3. The keyboard matrix: seven rows by eight columns, strobes on PIA0 port
   B, senses on port A; `sense()`; shift semantics (`'` is shift-7);
   how Color BASIC's `KEYIN` scans and debounces.
4. Pressing a key that software notices: counting column reads so a
   type-ahead holds each key until the ROM has seen it three times and
   released it once; the same path serving paste and MCP.
5. Host mapping: positional versus symbolic, `CLEAR` on Home and on the
   backtick, releasing the matrix when focus leaves.
6. Analog joysticks: no joystick register; the CPU ramps the DAC and reads
   the comparator on PA7; the mux selects on CA2 and CB2; six bits of
   resolution; buttons pulling row lines low.
7. High-resolution interfaces: RC one-shots timed from a trigger (Tandy
   26-3025 from the DAC, CoCo Max III from the PIA pins); real time versus
   CPU time under the speed poke; the CoCo Max Hi-Res Input Module as a
   different beast at `$FF90`.
8. Verifying: `tests/keyboard.rs`, `tests/joystick_bus.rs`, the hand
   assembled programs in `tests/hires_joystick_boot/`.

**Figures and screenshots**

- 9-1. The MC6821 register model.
- 9-2. PIA0 and PIA1 pin assignments on the CoCo.
- 9-3. The keyboard matrix.
- 9-4. Reading a joystick by successive approximation.
- 9-5. Screenshot: the key layout window (F10) with host keys.

**Listings drawn from:** `crates/coco-core/src/pia.rs` (`set_c1`,
`read_side`), `crates/coco-core/src/keyboard.rs` (`sense`, `char_key`),
`crates/coco-core/src/joystick.rs` (`compare`, `joystick_mux`),
`crates/coco-core/src/bus/pins.rs`, `crates/coco-core/src/hires_joystick.rs`
(`duration_cycles`), `crates/coco-egui/src/typeahead.rs` (`phase_done`),
`crates/coco-egui/src/keymap.rs`.

**Sources to verify against:** the files above and their tests; the code
comments citing MAME `coco.cpp` for the comparator and the hi-res timings.

**Try it:** write a BASIC loop that prints `JOYSTK(0)` and watch the value
change as the mouse moves; then switch the port to a hi-res interface and
watch the resolution change.

## Part IV: Video

From a byte in RAM to a pixel on a screen, three times: the VDG, the GIME,
and the television set.

### 10. The MC6847 VDG: Text, Semigraphics, and PMODE

**File:** `src/ch10-the-mc6847-vdg.md` · **Planned:** 16 pages

The CoCo 1 and 2 video chip and the SAM counter that feeds it. Alphanumeric
and semigraphic modes, the color and resolution graphics modes BASIC calls
`PMODE`, the two palettes, the fonts, and the discrete counter logic that
produces the right picture, including the wrong-looking pictures when a
program mismatches the SAM and VDG modes. How CoCoVM paints all of it onto
one 640 by 240 canvas.

**Sections**

1. The VDG's world: 32 by 16 characters, 256 by 192 pixels, nine colors,
   a border.
2. Alphanumerics: the 6-bit character code, inverse video in bit 6,
   semigraphics in bit 7; the MC6847T1 and true lowercase; the GIME's
   compatible alphanumerics.
3. Semigraphics 4 and 6, and why 8, 12 and 24 are not modeled.
4. Graphics: CG1 through CG6 and RG1 through RG6, the GM bits on PIA1 port
   B, two and four color modes, the CSS palettes, borders; what `PMODE 0`
   to `4` select.
5. The SAM video address generator: F0–F6 for the base, V0–V2 for the
   mode, the X and Y dividers, DA0 edges, DMA mode (V=7); mismatched
   pairings and the half-rows they repeat.
6. Painting the canonical canvas: pixel doubling, the active rectangle,
   whole-field snapshot on the CoCo 1/2 versus per-line on the CoCo 3.
7. Fonts and their provenance: MAME's MC6847 and T1 fonts under BSD.
8. Verifying with pixel probes: `tests/render_coco12/*`,
   `tests/sam_video_stream.rs`.

**Figures and screenshots**

- 10-1. A screen byte in alphanumeric mode.
- 10-2. Semigraphics 4 and 6 cells.
- 10-3. The graphics modes: resolution, colors, bytes per screen.
- 10-4. The SAM video counter and its dividers.
- 10-5. Screenshot: `PMODE 4` graphics on green and on buff.
- 10-6. Screenshot: a deliberately mismatched mode pairing.

**Listings drawn from:** `crates/coco-core/src/video.rs`,
`crates/coco-core/src/video/text.rs`, `crates/coco-core/src/video/graphics.rs`
(`decode_vdg_graphics`), `crates/coco-core/src/sam.rs`
(`SAMVideoAddressStream`), `crates/coco-core/src/machine/render.rs`
(`sample_coco_graphics`).

**Sources to verify against:** `NOTICE.md` (fonts), `tests/render*.rs`,
`tests/sam_video_stream.rs`, `tests/active_rect.rs`; the MC6847 datasheet
through the code comments.

### 11. The GIME: CoCo 3 Graphics

**File:** `src/ch11-the-gime.md` · **Planned:** 16 pages

Tandy's custom chip for the CoCo 3 as a video device: the registers at
`$FF90`–`$FF9F`, the sixteen palette registers, native text up to 80
columns with attributes, native graphics up to 640 pixels wide, the
vertical window, offsets and smooth scrolling, and the rule that some
registers are latched once per field while others take effect on the next
scanline. Per-scanline painting is what lets demos do what they do.

**Sections**

1. The GIME's video registers, one by one: `$FF98` (BP, BPI, MOCH, H50,
   LPR), `$FF99` (LPF, HRES, CRES), `$FF9A` border, `$FF9C` vertical
   scroll, `$FF9D`/`$FF9E` vertical offset, `$FF9F` horizontal offset and
   HVEN.
2. Native text: 32, 40, 64 and 80 columns; the attribute byte (foreground
   registers 8–15, background 0–7, blink, underline); lines per row and
   where the underline falls.
3. Native graphics: HRES and CRES, 1, 2 and 4 bits per pixel, bytes per
   row from 16 to 160, widths from 160 to 640; wide mode and the border.
4. Vertical geometry: LPF and the 192, 200, 210 and 225 line windows; the
   top of the active area.
5. Offsets and scrolling: the base address times eight, the 256-byte seam
   and HVEN, smooth scroll seeding the line within a row.
6. Latched per field or live per line: `FieldScan`, what waits for the
   next field (the base, the COCO flip) and what does not (mode, palette,
   border, offset), and the mid-frame tricks this enables.
7. The palette: six bits as RGB or as composite; MOCH monochrome.
8. Legacy mode: the COCO bit, the SAM compatibility registers under the
   GIME, lines per row by V bits.
9. Verifying: `tests/scanline_split.rs`, `tests/gime_modes.rs` booting the
   real ROM into `WIDTH 80` and `HSCREEN 2`, and the `demo_frames` harness
   against MAME screenshots.

**Figures and screenshots**

- 11-1. The GIME register map (video half).
- 11-2. The text attribute byte.
- 11-3. Bytes per row and pixels per byte for every HRES/CRES pair.
- 11-4. The vertical window for each LPF value on the 640 by 240 canvas.
- 11-5. The horizontal offset and the seam.
- 11-6. Screenshot: `WIDTH 80` text with attributes.
- 11-7. Screenshot: an `HSCREEN 2` picture and a mid-frame palette split.

**Listings drawn from:** `crates/coco-core/src/gime_video.rs`
(`FieldScan::latch`, `paint_scanline`), `crates/coco-core/src/gime.rs`
(register constants, `TEXT_COLS`, `GFX_BYTES_PER_ROW`),
`crates/coco-core/src/raster.rs` (`vertical_window`),
`crates/coco-core/src/gime/palette.rs`.

**Sources to verify against:** `DESIGN.md` §6 and its 2026-07 notes,
`tests/scanline_split.rs`, `tests/render_gime.rs`, `tests/gime_modes.rs`;
the code comments citing Super Extended BASIC Unravelled II and MAME
`gime.cpp`.

### 12. Through a Television: Composite Video, Artifacts, and Presentation

**File:** `src/ch12-through-a-television.md` · **Planned:** 12 pages

Why black and white stripes came out red and blue, and why the colors
sometimes swapped when you powered the machine on. NTSC in two pages, the
artifact color decoder ported from MAME, the CoCo 1/2 phase lottery and
the CoCo 3's BPI bit, then the host side: monitors, television processing,
aspect ratio and the cache that avoids uploading an unchanged frame.

**Sections**

1. NTSC in two pages: luminance, chrominance, the color burst, and why a
   3.58 MHz subcarrier and a 256-pixel row make artifact colors.
2. Artifacting on RG6: the six-pixel neighborhood, the correction table,
   blended colors, the two phases; CSS and GM0 as the conditions.
3. The phase lottery: random at reset on the CoCo 1/2, recorded in the
   snapshot so a restore replays it; BPI on the CoCo 3.
4. The composite palette: two 64-entry tables measured from hardware;
   MOCH.
5. The `Display` type: `Monitor(RGB | Composite)` and `TV(Color | BW)`,
   and the combinations it refuses to express.
6. Television processing: luma collapse in linear light, a horizontal
   blur, noise reseeded at 60 Hz, scanlines by doubling rows, overscan by
   cropping texture coordinates.
7. Aspect and scaling: a 640 by 240 canvas with tall pixels, letterboxed
   to 4:3, nearest for monitors and linear for televisions.
8. The presentation cache: a key plus a byte compare, so an unchanged frame
   costs nothing on the GPU.

**Figures and screenshots**

- 12-1. A composite scanline: luma, chroma, burst.
- 12-2. How stripes become colors: pixel pairs and the subcarrier.
- 12-3. The `Display` type as a diagram of allowed combinations.
- 12-4. Screenshot: the same RG6 picture on RGB, composite and color TV.
- 12-5. Screenshot: the two artifact phases side by side.

**Listings drawn from:** `crates/coco-core/src/video/artifact.rs`
(`neighborhood_key`, `factor_index`),
`crates/coco-core/src/machine/artifact_phase.rs`,
`crates/coco-egui/src/display.rs` (`Display`, `Processor::process`),
`crates/coco-egui/src/app/presentation.rs`.

**Sources to verify against:** `NOTICE.md` (the artifacter and palette
provenance), `tests/composite.rs`, `video/artifact_test.rs`,
`machine/artifact_phase_test.rs`, `display_test.rs`.

## Part V: Sound

### 13. Making Noise: The DAC, the Beeper, and the Audio Pipeline

**File:** `src/ch13-making-noise.md` · **Planned:** 12 pages

The CoCo has no sound chip. It has a six-bit DAC hung off a PIA, a
single-bit output, an analog multiplexer, and software that twiddles them
at the right moments. The chapter models that circuit, then follows a
sample from a cycle-stamped write to the host's audio device: the
per-scanline grid that replaced point sampling, the mixer, the resampler,
the ring buffer and what happens when it runs dry.

**Sections**

1. The circuit: the six-bit DAC on PIA1 port A, the single-bit sound on
   PB1, the MC14529 mux selected by PIA0 CA2 and CB2, SNDEN on PIA1 CB2,
   the cassette input as a fourth source.
2. What software does: `SOUND` and `PLAY` in BASIC, digitized speech
   loops, and why timing is everything.
3. Modeling the mux: hold when inhibited, a half-millisecond crossfade on
   source changes, gains per source.
4. The audio grid: cycle-stamped `AudioEvent`s replayed into four slots per
   scanline (about 62.9 kHz on NTSC); the aliasing that point sampling
   caused and the test that catches it.
5. The host pipeline: DC blocking, low-pass before decimation, a streaming
   linear resampler, master gain, the cpal callback and its ring buffer.
6. Underruns: holding the last frame and fading it out in 50 ms; what the
   perf results say about audio continuity.
7. Orchestra-90: two eight-bit latches, hard-panned stereo, always on.
8. Verifying: `tests/audio_grid.rs`, `tests/sound.rs`, `tests/orch90.rs`.

**Figures and screenshots**

- 13-1. The sound circuit: DAC, beeper, mux, cassette, speaker.
- 13-2. From a PIA write to a grid slot: the event replay.
- 13-3. The host pipeline, stage by stage.
- 13-4. Screenshot: the Orchestra-90 meters window.

**Listings drawn from:** `crates/coco-core/src/audio.rs` (`AudioMux`,
`snapshot_audio_inputs`), `crates/coco-core/src/machine/audio.rs`
(`flush_line_audio`), `crates/coco-core/src/bus/audio_bridge.rs`,
`crates/coco-egui/src/audio.rs` (the resampler),
`crates/coco-egui/src/audio/stream.rs` (`Callback::render`),
`crates/coco-core/src/orch90.rs`.

**Sources to verify against:** the files above and `tests/audio_grid.rs`;
`performance/README.md` ("Verify the audio fixture") and the audio results
directory; the code comments citing MAME `coco.cpp` for the mux and
crossfade.

### 14. Sound Chips and Synthetic Speech

**File:** `src/ch14-sound-chips-and-synthetic-speech.md` · **Planned:** 14 pages

Real sound chips arrived in cartridges. The SN76489 in the Games Master
Cartridge and the AY-3-8913 in the Sound/Speech Cartridge are classic
programmable sound generators; the SSC also carries a TMS7040
microcontroller running 4K of firmware and an SP0256 speech synthesizer.
CoCoVM emulates all of it, including the second CPU, and this chapter
explains how.

**Sections**

1. Programmable sound generators: tone counters, a noise LFSR, attenuation
   in 2 dB steps; the SN76489 at `$FF41` on a 4 MHz crystal, the AY-3-8913
   with its envelope generator and mixer; where each deviates from MAME on
   purpose.
2. The Games Master Cartridge: a banked ROM pak plus a PSG; why `$FF41`
   collides with the Becker port.
3. A computer in a cartridge: the Sound/Speech Cartridge's TMS7040, 2K of
   RAM, the AY and the SP0256; the host registers at `$FF7D` and `$FF7E`;
   the handshake (BUSY, SBY, the Sound Activity Circuit).
4. Emulating a second CPU: the `tms7000` crate (register file, peripheral
   file, timer, memory modes, interrupts), the board wiring of ports A to
   D, time-slicing the firmware with a cycle budget inside the machine's
   loop.
5. The SP0256-AL2: a microsequencer walking a bit-granular ROM, allophones,
   a twelve-pole lattice filter, 10 kHz output, interpolation.
6. The Sound Activity Circuit: a high-pass, a rectifier, a leaky
   integrator with hysteresis, feeding one status bit.
7. Verifying speech: tracing the firmware against MAME's `tracelog`,
   `tests/ssc/*` saying "Color Computer".

**Figures and screenshots**

- 14-1. A PSG channel: counter, flip-flop, attenuator.
- 14-2. The SSC board: TMS7040 ports and what they drive.
- 14-3. The SP0256 pipeline: ROM, microsequencer, excitation, filter.
- 14-4. Time-slicing the TMS7040 inside the 6809's scanline.

**Listings drawn from:** `crates/coco-core/src/sn76489.rs`,
`crates/coco-core/src/ay8913.rs`, `crates/coco-core/src/cart/gmc.rs`,
`crates/coco-core/src/ssc.rs` (`run_firmware`), `crates/coco-core/src/ssc/board.rs`
(`write_port_c`), `crates/coco-core/src/ssc/sac.rs`,
`crates/coco-core/src/sp0256/lpc.rs` (`update_one`),
`crates/coco-core/src/sp0256.rs` (`step`), `crates/tms7000/src/decode.rs`,
`crates/tms7000/src/memory.rs`.

**Sources to verify against:** `NOTICE.md` (the TMS7000 port and SP0256
lineage), `crates/tms7000/tests/firmware_boot.rs`, `tests/ssc/*`,
`scripts/ssc-trace-diff.py`; the SSC manual's Appendix A through
`ssc/commands.rs`.

## Part VI: Storage and Peripherals

### 15. Cassettes

**File:** `src/ch15-cassettes.md` · **Planned:** 8 pages

Bits as tones on a tape. Color BASIC's cassette format, the asymmetric
waveform the ROM really produces, the relay that spins the motor and the
half second it needs, and how CoCoVM plays `.cas` and `.wav` files into the
PIA and records what BASIC writes back.

**Sections**

1. The interface: the relay on PIA1 CA2, the DAC as output, the comparator
   on PIA1 PA0 as input.
2. The format: `$55` leader, `$3C` sync, blocks with type, length,
   payload and checksum; a 0 bit near 1100 Hz and a 1 bit near 2060 Hz,
   each one cycle, LSB first.
3. The waveform the ROM makes: measured half-cycle lengths, and why a
   symmetric wave fails the ROM's demodulator.
4. Playback: synthesizing the squared signal per cycle; the motor spin-up
   delay that `CLOAD` depends on.
5. Recording: timestamped DAC changes, a period threshold, a hunt-and-lock
   byte assembler, auto-finalizing after the motor stops, splicing at the
   head.
6. WAV files: 8-bit PCM at 44.1 kHz on the way out, hysteresis and
   polarity detection on the way in.
7. Verifying: `tests/cassette.rs`, `tests/coco2_boot/cassette.rs`, the
   calibration example.

**Figures and screenshots**

- 15-1. A cassette block.
- 15-2. The two bit tones, with the measured half-cycles.
- 15-3. The recording state machine.
- 15-4. Screenshot: the status bar's tape icon and counter during `CLOAD`.

**Listings drawn from:** `crates/coco-core/src/cassette.rs` (`input_bit`,
the timing constants), `crates/coco-core/src/cassette/demodulate.rs`
(`bits_to_bytes`), `crates/coco-core/src/cassette_wav.rs`
(`choose_best_decode`).

**Sources to verify against:** the files above,
`crates/coco-core/examples/cassette_calibrate.rs`, `tests/cassette*.rs`.

### 16. Floppy Disks: The WD1773 and the FD-502

**File:** `src/ch16-floppy-disks.md` · **Planned:** 14 pages

The FD-502 controller let a 0.9 MHz processor keep up with a floppy drive
by stopping the processor. The chapter covers Disk BASIC's view of the
controller, the WD1773's four command types, the DSKREG latch, the HALT*
and NMI handshake, the timing that real drivers depend on, the JVC/DSK
image format with its OS-9 sniffing, and formatting by parsing an MFM
stream.

**Sections**

1. Disk BASIC and the FD-502: the cartridge, the `DK` probe at `$C000`,
   the registers at `$FF40`–`$FF4B`.
2. DSKREG: drive selects, side, density and NMI enable, motor, HALT
   enable, precompensation; the drive-select priority.
3. The WD1773: Type I seeks, Type II sector reads and writes, Type III
   read address and write track, Type IV force interrupt; the status bits
   that change meaning with the command type.
4. Keeping up by halting: DRQ, INTRQ, HALT* and NMI; the first instruction
   after HALT release (Chapter 8) and the last byte of a sector.
5. Timing that drivers depend on: DRQ every 30 cycles, a first-byte latency
   that NitrOS-9's `boot_1773` needs, an INTRQ that trails the last DRQ.
6. Images: JVC headers and defaults, headerless images and the OS-9 LSN0
   sniff, two-sided interleave, growth under formatting.
7. Formatting: Write Track as a mark-triggered MFM parser (gap, sync, ID
   field, data field), sectors written as they complete.
8. Write-back policy: dirty images written at stop and suspend; what a
   snapshot stores (the transfer buffer) and does not (the image).
9. Verifying: `tests/fdc/*`, `tests/fd502_hdbdos_test.rs`,
   `tests/snapshot_fdc.rs`.

**Figures and screenshots**

- 16-1. The FD-502 registers and DSKREG bits.
- 16-2. A sector read as a timeline: command, HALT, DRQs, INTRQ, NMI.
- 16-3. The JVC header and the two-sided track layout.
- 16-4. The Write Track parser states.
- 16-5. Screenshot: `DIR` of a disk and the status bar's drive icon.

**Listings drawn from:** `crates/coco-core/src/fdc/disk_cart.rs`
(`dskreg`, `update_lines`, `halt_asserted`), `crates/coco-core/src/wd1773.rs`
(timing constants), `crates/coco-core/src/wd1773/transfer.rs`
(`feed_write_track_byte`), `crates/coco-core/src/fdc/jvc.rs`
(`sniff_os9_sides`).

**Sources to verify against:** the files above and `tests/fdc/*`; the code
comments citing the WD1773 datasheet, NitrOS-9 `boot_1773` and DSKCON.

### 17. Cartridges and the Multi-Pak Interface

**File:** `src/ch17-cartridges-and-the-multi-pak.md` · **Planned:** 12 pages

The cartridge port as a bus extension: its select and interrupt lines, ROM
paks that start themselves, banked paks, the gotcha that keeps a 32K
cartridge from booting, and the Multi-Pak Interface that routes four slots
through one register. Also the design question every emulator faces here:
trait objects or an enum.

**Sections**

1. The connector: CTS*, SCS*, CART*, HALT*, NMI*, the Q clock, and what
   each means to the CPU and the GIME.
2. ROM paks: autostart by tying CART* to Q, mirror-filled undersized dumps,
   and the half-select swap that 32K paks need.
3. Banked paks and the `$FF40` latch; the Games Master Cartridge again.
4. The Multi-Pak Interface: `$FF7F`, the SCS and CTS slot fields, the
   front switch, the block after a software write, what is broadcast to
   every slot and what goes to one.
5. Designing `Cart`: a closed enum so snapshots serialize; the hooks a
   cartridge can implement (`read`, `write`, `rom_read`, `halt_asserted`,
   `take_nmi`, `cart_interrupt`, `generator_sample`); `Custom` for tests.
6. Knowing what was inserted: the ROM database with CRC32s from XRoar, the
   advisory validation that lets unknown ROMs boot.
7. The other paks in one page each: the Disto real-time clock, the RS-232
   Pak, Orchestra-90, the Sound/Speech Cartridge, the CoCo Max module,
   with pointers to their chapters.
8. Verifying: `tests/cart.rs`, `tests/mpi.rs`, `tests/gmc.rs`,
   `tests/cocomax.rs`, `tests/vhd_boot.rs` through an MPI slot.

**Figures and screenshots**

- 17-1. The cartridge connector's signals.
- 17-2. The Multi-Pak select register and routing.
- 17-3. The `Cart` enum and its variants.
- 17-4. Screenshot: the New Machine dialog's cartridge picker with a
  recognized ROM.

**Listings drawn from:** `crates/coco-core/src/cart.rs`,
`crates/coco-core/src/cart/cart_enum.rs`, `crates/coco-core/src/cart/rompak.rs`
(`ROM_PAK_HALF_SWAP`), `crates/coco-core/src/cart/multipak.rs`,
`crates/coco-core/src/rom_db.rs`.

**Sources to verify against:** the files above; `tests/mpi.rs`; the code
comments citing MAME's `m_block` and the trace-diff finding on empty-slot
reads.

### 18. Hard Disks and DriveWire

**File:** `src/ch18-hard-disks-and-drivewire.md` · **Planned:** 14 pages

Two ways to give a CoCo a hard disk that never existed in 1986: an emulated
block device at `$FF80` that NitrOS-9 and HDB-DOS already know how to talk
to, and DriveWire, a serial protocol that turns a host computer into a file
server. The chapter covers both, then the parts of DriveWire that go beyond
disks: serial channels, `dw` commands, named objects, host shares with
their path confinement, and printing.

**Sections**

1. The virtual hard disk: `$FF80`–`$FF86`, a 24-bit sector number,
   read, write and flush, a status byte; flat images of 256-byte sectors;
   transfers through the MMU-mapped address space.
2. HDB-DOS: Disk BASIC with a hard-disk driver, over the VHD or over
   DriveWire.
3. DriveWire: the protocol and its opcodes; the Becker port at `$FF41`
   and `$FF42`; sector reads with a 16-bit checksum; the transaction
   timeout in CPU cycles; HDB-DOS geometry remapping.
4. Virtual serial channels: `/TERM`, `/N1` to `/N13`, `/MIDI`; buffers
   without flow control; stale handles.
5. `dw` commands from the guest: `dw server dir`, `dw server list`,
   `dw disk show`, `insert`, `eject`; result codes; streamed replies.
6. Named objects: drives 255 downward, leases, reopened by name on
   restore.
7. Host shares: lexical parsing of guest paths, canonicalized roots,
   symlinks that may not leave, the race that remains; reader and writer
   leases across machines; a bounded host executor thread.
8. Printing through DriveWire: jobs, parts, outputs, retries.
9. Verifying: `tests/vhd_boot.rs` booting NitrOS-9 to a shell,
   `tests/drivewire_boot.rs` running `DIR` and `SAVE`, the channel and
   share tests.

**Figures and screenshots**

- 18-1. The VHD register window and a transfer.
- 18-2. A DriveWire READ transaction on the wire.
- 18-3. The channel map and a `dw` command round trip.
- 18-4. Path confinement: guest path to host path.
- 18-5. Screenshot: the DriveWire tab of a machine's settings with shares.
- 18-6. Screenshot: NitrOS-9 listing a host share.

**Listings drawn from:** `crates/coco-core/src/vhd.rs`,
`crates/coco-core/src/bus/vhd_bridge.rs`, `crates/coco-core/src/drivewire.rs`
(`checksum_of`), `crates/coco-core/src/drivewire/transfer.rs`,
`crates/coco-core/src/bus/io.rs` (the Becker intercept),
`crates/coco-core/src/drivewire/share/path.rs` (`GuestPath::parse`),
`crates/coco-core/src/drivewire/named.rs`, `crates/coco-core/src/drivewire/host.rs`.

**Sources to verify against:** the files above; `tests/drivewire_*.rs`,
`tests/vhd*.rs`; the code comments citing MAME `coco_vhd.cpp`, NitrOS-9
`emudsk` and the DriveWire 4 Java server.

### 19. Printers, Serial Ports, and the Clock

**File:** `src/ch19-printers-serial-ports-and-the-clock.md` · **Planned:** 12 pages

The CoCo's serial port is a software UART in ROM, bit-banged through a PIA
pin. The chapter decodes it in CPU cycles, then feeds it to two emulated
dot-matrix printers that print onto a modeled sheet of fanfold paper, adds
the RS-232 Pak with its real ACIA, and ends with a clock chip that keeps
time across pauses.

**Sections**

1. The bit-banger: a start bit, eight data bits, a stop bit at 600 baud
   by default; a bit period in CPU cycles so `POKE 150` and the speed poke
   work for free; rejecting false starts.
2. Paper as a model: dots on a grid of 1/432 inch by 1/3600 inch so every
   pitch and feed is an integer; dirty rows for repaint.
3. The DMP-105: a 12-dot cell, three pitches, escape codes for elongation,
   bold, line feeds and graphics; a font that is an approximation and says
   so.
4. The DMP-130: two grammars (Tandy and IBM), near-letter-quality half
   dots, tabs and country codes.
5. The paper window and export: a pure rasterizer, fanfold with sprocket
   holes and green bars, PNG and PDF on a worker thread with a memory cap.
6. The RS-232 Pak: a 6551 ACIA at `$FF68`, frame timing from the 1.8432
   MHz crystal, loopback, TCP and PTY endpoints, what the model
   approximates.
7. The Disto real-time clock: an MSM6242 in nibbles at `$FF50`–`$FF53`,
   a time source injected from the host, an offset so `setime` sticks and
   pauses do not drift.
8. Verifying: `tests/dmp105_boot.rs` (`LLIST` on the real ROM),
   `tests/bitbanger*.rs`, `tests/rs232.rs`, `tests/rtc.rs` against
   NitrOS-9's clock driver.

**Figures and screenshots**

- 19-1. A bit-banged byte on the TX pin.
- 19-2. The paper coordinate system.
- 19-3. Screenshot: the printer paper window showing an `LLIST`.
- 19-4. The ACIA registers.
- 19-5. The MSM6242 register nibbles.

**Listings drawn from:** `crates/coco-core/src/bitbanger.rs`
(`DEFAULT_BIT_PERIOD`, the RX state machine), `crates/coco-core/src/printer.rs`,
`crates/coco-core/src/dmp105/protocol.rs`, `crates/coco-egui/src/paper_render.rs`,
`crates/coco-core/src/acia6551.rs`, `crates/coco-core/src/rtc/msm6242.rs`.

**Sources to verify against:** the files above and their tests; the code
comments citing the printer manuals, MAME's 6551 baud math and the
NitrOS-9 `clock2_disto4` driver.

## Part VII: The Desktop Application

The host side: keeping an emulated machine at real time inside a GUI
application, managing many of them, saving them, debugging them, and
letting other programs drive them.

### 20. The Frontend: Windows, Frames, and Real Time

**File:** `src/ch20-the-frontend.md` · **Planned:** 14 pages

CoCoVM runs its machines on the UI thread, inside an immediate-mode GUI, and
still holds 60 fields per second with audio that does not stutter. The
chapter explains how: the frame as a unit of work, the field-debt
accumulator, repaint deadlines aligned to a shared epoch, cushions for
background windows, fast-forward in slices, and the input paths from the
host keyboard, mouse and gamepad into the core.

**Sections**

1. eframe and egui: immediate mode in one page; one root application, one
   viewport per machine window, the fallback for backends without native
   windows.
2. The frame: input, owed fields, audio, texture, schedule.
3. The field-debt accumulator: decoupling emulation speed from the display
   refresh rate; the cap on fields per update; dropping time after a
   stall.
4. Deadline scheduling: absolute deadlines, a process-wide epoch so
   machines wake in phase, focus and minimized policies, the audio cushion
   and paying it back.
5. Fast-forward: 50 ms slices so the manager stays responsive; resetting
   the clock afterward.
6. Input: hotkeys consumed before the matrix snapshot, the type-ahead
   queue, mouse as joystick with the active rectangle, gamepads through
   one shared gilrs instance, releasing the matrix on focus loss.
7. Chrome: toolbar, menus, the status bar's painted icons and activity
   latches, icon-only modes.
8. Measuring it: what the scheduling results showed (CPU from about 20% to
   4% for one machine), with a pointer to Chapter 26.

**Figures and screenshots**

- 20-1. The frame loop.
- 20-2. The field-debt accumulator over a stall.
- 20-3. Deadlines aligned to the epoch for two machines.
- 20-4. Input paths into the keyboard matrix and joystick pots.
- 20-5. Screenshot: a VM window with toolbar, status bar and the Disks
  menu open.

**Listings drawn from:** `crates/coco-egui/src/app/frame.rs` (the
accumulator, `adjust_audio_cushion`), `crates/coco-egui/src/app/scheduling.rs`
(`advance`), `crates/coco-egui/src/app/fast_forward.rs`,
`crates/coco-egui/src/manager/vm_windows.rs` (the viewport loop),
`crates/coco-egui/src/joy.rs`, `crates/coco-egui/src/status_icons.rs`
(`ActivityLatch`).

**Sources to verify against:** `performance/scheduling.md`, the scheduling
results directory, `app/*_test.rs`, `ui_tests/*`.

### 21. The Virtual Machine Manager

**File:** `src/ch21-the-virtual-machine-manager.md` · **Planned:** 14 pages

What makes CoCoVM an appliance rather than a program that takes a ROM path
on the command line: machine definitions as TOML files, templates, starter
machines, asset downloads with verification, ROM detection, thumbnails, a
three-state lifecycle, and the dialogs that keep a running machine from
being lost.

**Sections**

1. Directories: configuration versus data, per-machine folders, templates,
   save-state slots; Windows differences.
2. Machine definitions: the schema section by section (`[hardware]`,
   `[media]`, `[drivewire]`, `[peripherals]`, `[ports]`, `[ui]`,
   `[stats]`); DTOs kept apart from the core's config; unknown keys
   preserved for forward compatibility; cross-checks at load.
3. Lifecycle: Powered Off, Running, Suspended; status derived, never
   stored; Stop as the power switch; the order of operations on resume so a
   failure never loses the frozen state.
4. Templates and presets: the four built-ins, seeding starter machines
   under a lock, deleted built-ins that stay deleted, copying media per
   machine, Save as Template.
5. First run: what the asset bundle contains, streaming the archive, the
   stall guard; the NitrOS-9 download with its pinned SHA-256 and atomic
   rename.
6. ROM detection: the status per image (verified, unrecognized, mismatch,
   missing); composing a CoCo 1/2 ROM from parts.
7. Thumbnails and the welcome pane: caches with budgets, previews
   letterboxed to 4:3.
8. Leaving: the quit and close dialogs, per-machine suspend or shut down,
   retries.
9. Configuration: `config.toml`, flags and environment variables, the
   precedence rule and the `*_overridden` flags; the update check.

**Figures and screenshots**

- 21-1. The directory layout on each platform.
- 21-2. A machine definition annotated.
- 21-3. The lifecycle state diagram with the files each transition touches.
- 21-4. Screenshot: the manager with a running, a suspended and a powered
  off machine.
- 21-5. Screenshot: the Templates tab in Settings.
- 21-6. Screenshot: the ROMs table in the detail pane.

**Listings drawn from:** `crates/coco-egui/src/machine_def/dto.rs`,
`crates/coco-egui/src/machine_def/io.rs`, `crates/coco-egui/src/manager/lifecycle.rs`
(resume), `crates/coco-egui/src/manager/presets.rs`,
`crates/coco-egui/src/nitros9.rs` (`unpack_eou`), `crates/coco-egui/src/config.rs`
(`resolve`), `crates/coco-egui/src/paths.rs`.

**Sources to verify against:** `README.md` (templates, configuration),
`CHANGELOG.md` 0.9.0 and 0.8.0, `machine_def/*_test.rs`,
`manager/*_test.rs`, `ui_tests/manager_*`.

### 22. Save States

**File:** `src/ch22-save-states.md` · **Planned:** 10 pages

A snapshot is the whole machine minus what it must not contain: ROMs,
media images, host handles. The chapter opens the `.ccstate` container,
explains the serde patterns that make an owned tree of structs
serializable, the media references with their hashes, the restore steps,
and the defenses against a hostile or merely stale file. Then the frontend
features built on it: suspend, quick slots, templates.

**Sections**

1. What state is, and what it is not: ROMs re-injected, media by
   reference, host endpoints rebound, scratch buffers rebuilt.
2. The container: the `CCSTATE` magic, a container version and a schema
   version, gzip over CBOR; the exact-version policy before 1.0.
3. Serde patterns: `#[serde(skip)]` with `after_restore`, rederiving the
   bus variant from the config, byte arrays past serde's 32-element limit,
   borrowing twins to avoid cloning.
4. Media by reference: paths and SHA-256 digests, streaming hashes for
   gigabyte images, verify results (OK, mismatch, missing) and what the
   frontend does with each.
5. Restoring in order: identity, shape validation (RAM length, cart tree,
   scheduler invariants), media reattachment, notes for degraded state.
6. Hostile files: the inflation cap and the one-more-byte probe, refusing
   custom carts and busy hosts, the mutation tests that assert an error and
   never a panic.
7. In the frontend: suspend writes a thumbnail then the state; quick slots
   and their chords; the variant prompt; toasts with warnings.

**Figures and screenshots**

- 22-1. The `.ccstate` file layout.
- 22-2. What travels in a snapshot and what is reattached.
- 22-3. The restore steps as a pipeline.
- 22-4. Screenshot: the State selector with quick slots.

**Listings drawn from:** `crates/coco-core/src/snapshot/codec.rs`
(`gunzip`), `crates/coco-core/src/snapshot/payload.rs`,
`crates/coco-core/src/snapshot/restore.rs`, `crates/coco-core/src/serde_util.rs`,
`crates/coco-core/src/bus.rs` (the `serde` attributes),
`crates/coco-egui/src/save_state/restore.rs`.

**Sources to verify against:** `DESIGN.md` §9,
`tests/snapshot_engine/hostile_payload.rs`, `tests/snapshot_roundtrip.rs`,
`tests/snapshot_media.rs`, `save_state/*_test.rs`.

### 23. The Debugger

**File:** `src/ch23-the-debugger.md` · **Planned:** 10 pages

A debugger that cannot disturb the machine it inspects: every view reads
through `peek`, watchpoints cost nothing when none are set, and a tripped
breakpoint pauses the machine through the same flag as the Pause button.
The chapter shows the panels, the core facilities behind them, and the
tricks that make stepping and resuming behave.

**Sections**

1. Panels: Controls, Registers, Disassembly, Memory (logical or physical),
   Stack, Hardware; the viewport and the floating fallback; the `debug-ui`
   feature.
2. Reading without side effects: `peek` twins on the bus, the PIAs, the
   cartridges.
3. Breakpoints: per-PC entries, hit counts, skipping the check on the first
   iteration so a resume does not re-trigger.
4. Watchpoints: a lean table installed only while running, the first hit
   per step, the `Option` that keeps the fast path.
5. Stepping: in, over, out, by scanline, run to cursor; the budgets that
   keep a runaway run bounded.
6. The trace ring and its export, in the format the diff tools read.
7. The Hardware panel: GIME registers decoded, the MMU map, both PIAs, the
   cartridge lines.
8. Sharing with MCP: the same `Debugger` behind the window and the tools.

**Figures and screenshots**

- 23-1. Screenshot: the debugger paused at a breakpoint, all panels.
- 23-2. The watch table's life cycle around a run.
- 23-3. Screenshot: the Hardware panel.

**Listings drawn from:** `crates/coco-core/src/debug.rs` (`run_loop`,
`install_watches`), `crates/coco-core/src/bus.rs` (`note_watch`),
`crates/coco-core/src/bus/peek.rs`, `crates/coco-egui/src/debugger/remote.rs`.

**Sources to verify against:** `tests/debug.rs`, `debugger_test.rs`,
`debugger/remote_test.rs`; `README.md` on debugger availability.

### 24. Driving the Machine from Outside: The MCP Server

**File:** `src/ch24-the-mcp-server.md` · **Planned:** 14 pages

CoCoVM answers the Model Context Protocol from inside the application, so
an AI agent or a script can start a machine, type a program, read the
screen, poke memory and step the CPU. The chapter covers the transport and
its guards, the catalog of tools, how a request crosses from a socket
thread to the frame loop without blocking either, and how `enter_basic`
reads BASIC's error messages off the screen.

**Sections**

1. Why a protocol: automation, testing, and agents as users.
2. Transport: streamable HTTP with JSON responses only, JSON-RPC, three
   negotiated protocol versions and the features each gates; sessions with
   an idle timeout; the limits (connections, queue, sizes).
3. Guards: loopback by default, the `Origin` check against DNS rebinding,
   the optional bearer token compared in constant time over digests, what
   `control_bind_all` requires.
4. The tools by purpose: lifecycle, observation, input, waiting, memory,
   media, cartridges, state, debugger; resources for the screen; structured
   output.
5. From socket to VM: `Incoming` and `ReplyHandle`, draining up to eight
   requests per frame, immediate versus deferred actions, pending
   conditions checked after the fields run, abandoned clients pruned,
   fast-forward owned by the request.
6. `enter_basic`: validating the listing up front (length, characters, the
   measured 249-character line), typing line by line, finding `?SN ERROR`
   two rows above the cursor.
7. A session with Claude Code: registering the endpoint, a transcript that
   writes and debugs a program, what the agent could and could not see.
8. Verifying: the `Backend` trait and mocked tests, `control/*_test.rs`,
   the `control-load` performance scenario.

**Figures and screenshots**

- 24-1. The layers: HTTP, JSON-RPC, MCP, tools, backend.
- 24-2. A tool call's path from a connection thread to the frame loop and
  back.
- 24-3. The pending-condition state machine.
- 24-4. Screenshot: Claude Code driving a machine, with the screen
  resource attached.

**Listings drawn from:** `crates/coco-egui/src/control.rs`,
`crates/coco-egui/src/control/auth.rs`, `crates/coco-egui/src/control/http.rs`
(the `Origin` check), `crates/coco-egui/src/manager/control/dispatch.rs`
(`start_deferred`), `crates/coco-egui/src/manager/control/pending.rs`
(`Outcome`), `crates/coco-egui/src/control/enter_basic.rs`.

**Sources to verify against:** `README.md` ("Control a VM with MCP"),
`CHANGELOG.md` (Unreleased, 0.8.0), `control/*_test.rs`,
`manager/control/*_test.rs`.

## Part VIII: Craft

### 25. Verifying Against Reality

**File:** `src/ch25-verifying-against-reality.md` · **Planned:** 12 pages

The chapter about method. Where the truth comes from when two references
disagree, how the test suite is layered from unit tests beside each module
to boot tests that read the screen, how user-interface code is tested
without a display, why known gaps are documented rather than hidden, and
four case studies where a wrong number was caught.

**Sections**

1. Sources of truth, ranked: measurements on hardware, service manuals and
   datasheets, disassembled ROMs, reference emulators, community
   references; what to do when they disagree.
2. Unit tests beside the code: the `_test.rs` convention and what it
   buys.
3. Boot tests: decode the text screen, run fields until `OK`, assert; the
   asset bundle and skipping gracefully; what needs `coco3.rom`.
4. Testing a GUI headlessly: egui_kittest, the hover-then-click rule,
   windows absent for one frame.
5. Hostile inputs: snapshot mutations, DriveWire paths, downloads.
6. Trace diffs as the final arbiter (Chapter 6 revisited for the whole
   machine and for the SSC's firmware).
7. Known gaps as documentation: the register of unverified behaviors and
   how the text of this book reflects it.
8. Four cases: the timer clock that was off by a factor of four in a
   reference, the vector page that a hardware test settled, the cassette
   waveform the ROM really makes, the sector byte that a halt could drop.

**Figures and screenshots**

- 25-1. The verification pyramid.
- 25-2. A boot test's loop.
- 25-3. The known-gaps register (a table).

**Listings drawn from:** `crates/coco-core/tests/alive.rs`,
`crates/test-assets/src/fetch.rs` (`ensure_present`),
`crates/coco-egui/src/ui_tests/harness.rs` (`click`),
`crates/coco-core/tests/snapshot_engine/hostile_payload.rs`.

**Sources to verify against:** `README.md` ("Develop CoCoVM"), the
`KNOWN GAP` and `UNVERIFIED` comments across the core, `.claude/agents/hw-verify.md`.

### 26. Performance

**File:** `src/ch26-performance.md` · **Planned:** 8 pages

How fast must an emulator be, how do you measure it honestly, and what
actually moved the needle. The harness with its scenarios, histograms and
allocation counters; the rule of no absolute timing assertions; and the
results: zero-allocation fields, a presentation cache, deadline scheduling,
a preview cache, a bus fast path.

**Sections**

1. Goals: 60 fields per second with headroom, several machines at once,
   no audio dropouts.
2. Measuring: headless core throughput versus native scenarios, fresh
   processes, warmup and windows, recorded focus state; why there are no
   timing assertions in CI.
3. Counting allocations with a wrapper allocator; zero-cost
   instrumentation behind a feature.
4. What moved the needle, with before and after numbers from the results
   directories.
5. What did not, and what measurement cannot see (GPU time, input to
   photon).

**Figures and screenshots**

- 26-1. The two harnesses.
- 26-2. Before and after: CPU per machine across the optimizations.

**Listings drawn from:** `crates/coco-core/examples/perf/allocations.rs`
(`CountingAllocator`), `crates/coco-egui/src/perf.rs`,
`scripts/perf/baseline.py` (the scenario table).

**Sources to verify against:** `performance/README.md`,
`performance/scheduling.md`, each `RESULTS.md` under `performance/results/`.

### 27. Building, Packaging, and Releasing

**File:** `src/ch27-building-packaging-and-releasing.md` · **Planned:** 8 pages

From a workspace to signed binaries on three operating systems: the Cargo
features, the dev profile that optimizes the core but not the frontend,
macOS bundling, signing and notarization, the Linux installer, the Windows
resources, the release workflow with its immutable tags, and the licensing
that lets a GPL emulator reuse BSD tables and ship permissive CPU cores.

**Sections**

1. The workspace: five crates, one version, the `debug-ui`, `perf` and
   `serde` features, optimization levels in development.
2. Platforms: macOS bundle and `.icns`, codesign and `notarytool`; Linux
   tarball, `install.sh` and the desktop entry; Windows icon and version
   block from `build.rs`.
3. Releasing: changelog discipline, draft releases, the tag the owner
   pushes, why a published release is forever.
4. Licenses: GPL for the machine, MIT or Apache for the CPU cores, BSD
   attributions for MAME material, copyrighted ROMs kept out of the
   repository and fetched on first run.

**Figures and screenshots**

- 27-1. The release pipeline.
- 27-2. Licenses by crate.

**Listings drawn from:** `Cargo.toml`, `packaging/macos/bundle.sh`,
`packaging/linux/install.sh`, `crates/coco-egui/build.rs`.

**Sources to verify against:** `BUILD.md`, `packaging/README.md`,
`NOTICE.md`, the release notes in the private wiki.

## Back matter

### Afterword: Building an Emulator with AI Agents

**File:** `src/afterword.md` · **Planned:** 6 pages

CoCoVM was built in part to see how far AI coding agents could go on a
project that demands hardware accuracy. The afterword tells that story
honestly: the roles the agents were given (verify a hardware claim,
implement a verified change, run the checks, debug a trace divergence),
the review gates, the places where an agent's confident wrong number cost a
week, and what carried over as practice. Optional; the owner decides
whether it ships.

**Sections**

1. The experiment and its rules.
2. Roles: `hw-verify`, `coco-impl`, `quick-check`, `trace-debug`; cheap
   models for routine work, expensive ones for root causes.
3. Gates: a review before every pull request, reviewers on every pull
   request.
4. What worked, what did not, and what a human still has to do.

**Listings drawn from:** `.claude/agents/*.md` (role descriptions),
`.claude/hooks/pr-gate.sh`.

**Sources to verify against:** `README.md` ("About this project"), the
agent definitions, the owner's own account.

### Appendix A. CoCo I/O Register Reference

**File:** `src/appendix-a-io-registers.md` · **Planned:** 8 pages

Every address from `$FF00` to `$FFFF` as CoCoVM decodes it: device, bits,
read and write behavior, model differences, and the chapter that explains
it. Built from `crates/coco-core/src/bus/regs.rs`, `bus/io.rs`, `gime.rs`,
`sam.rs`, `fdc/disk_cart.rs`, `vhd.rs`, `cart/multipak.rs`, `rs232.rs`,
`rtc.rs`, `ssc.rs`, `orch90.rs`.

### Appendix B. MC6809 Opcode Map and Cycle Table

**File:** `src/appendix-b-mc6809-opcodes.md` · **Planned:** 6 pages

The base page and the `$10` and `$11` pages as tables, with mnemonic,
addressing mode, bytes and cycles as the `mc6809` crate implements them,
and the undocumented aliases marked. Built from
`crates/mc6809/src/exec.rs`, `exec/exec_data.rs` and `disasm/tables.rs`.

### Appendix C. Machine Definition File Reference

**File:** `src/appendix-c-machine-definition.md` · **Planned:** 4 pages

The `<slug>.toml` schema: every section and key, its type, default and
allowed values, with a complete annotated example. Built from
`crates/coco-egui/src/machine_def/*.rs`.

### Appendix D. MCP Tool Reference

**File:** `src/appendix-d-mcp-tools.md` · **Planned:** 6 pages

The tools and resources the server offers, grouped as in Chapter 24, each
with its arguments, limits, whether it works while the machine runs, and
its structured output. Built from `crates/coco-egui/src/control/tool_defs/*.rs`.

### Appendix E. Further Reading

**File:** `src/appendix-e-further-reading.md` · **Planned:** 3 pages

Manuals and datasheets (the CoCo 3 Service Manual, Super Extended BASIC
Unravelled II, the MC6809 programming manual, the MC6847, MC6883, MC6821,
WD1773 and MSM6242 datasheets), community references (Sock Master's GIME
page, the NitrOS-9 project), the other emulators and their source, and the
books and sites the history chapter relied on.

### Glossary

**File:** `src/glossary.md` · **Planned:** 3 pages

Terms the book defines, from *artifact color* to *wired-OR*, with the
chapter that introduces each.

## Page budget

| Part | Chapters | Pages |
|---|---|---:|
| Front matter | Preface | 6 |
| I. Orientation | 1–3 | 38 |
| II. The Processor | 4–6 | 42 |
| III. Memory, Time, and Glue | 7–9 | 46 |
| IV. Video | 10–12 | 44 |
| V. Sound | 13–14 | 26 |
| VI. Storage and Peripherals | 15–19 | 60 |
| VII. The Desktop Application | 20–24 | 62 |
| VIII. Craft | 25–27 | 28 |
| Back matter | Afterword, Appendices A–E, Glossary | 36 |
| **Total** | | **388** |

The PDF build produces no index yet; if one is added, it is not budgeted.

## Production plan

1. The owner reviews this outline and `STYLE.md`; titles, the afterword and
   the toolchain are the open decisions.
2. Chapters are written one per pull request, each against the pinned
   commit, in this order: 3, 4, 5, 6 (the spine of the emulator), then 7,
   8, 9, then 10, 11, 12, then 13, 14, then 15 to 19, then 20 to 24, then
   25 to 27, then 1 and 2 last (they summarize everything else and need
   the most screenshots), then the appendices and glossary, then the
   afterword.
3. Figures are drawn with each chapter. Screenshots of the emulated screen
   are produced headlessly; screenshots of the desktop application are
   listed in each pull request for the owner to capture.
4. After every part, `just stats` is compared with this budget and the
   budget is corrected, not the chapters.
5. A full read-through for voice and cross-references once every chapter
   exists, then the PDF build.
