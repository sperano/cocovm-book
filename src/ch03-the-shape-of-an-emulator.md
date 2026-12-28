# The Shape of an Emulator

A Color Computer starts with an MC6809E reading a reset vector. Within a
fraction of a second it has fetched thousands of instructions, touched RAM and
ROM, configured two PIAs and the video hardware, scanned the keyboard, and
painted a BASIC prompt. CoCoVM produces the same result without any of those
parts being present. The prompt is the visible proof that a collection of Rust
structs has agreed on what the missing hardware would have done.

That agreement is the emulator. The word sometimes suggests a CPU interpreter,
but a useful machine emulator is much larger: it implements the behavior at the
pins around the processor as well as the instructions inside it. It must decide
which device receives each address, when an interrupt becomes visible, which
pixel a byte produces, and how a sound made in emulated time reaches a host audio
device. The desktop window is only the outermost layer.

This chapter gives you a map of CoCoVM before we visit those details. By the end,
you can follow one instruction through the CPU and bus, follow one field through
the timing loop, and know where to look when a later chapter names a device. The
map has two landmarks: a tiny `Bus` trait and an ownership split in `Machine`.
Nearly every other design choice grows from them.

## How Close Is Close Enough?

An emulator is a program that reproduces hardware behavior closely enough that
software written for the hardware cannot distinguish the model in the ways that
matter. “Closely enough” is not one fixed point. It is a stack of promises.

At the instruction level, the processor must produce the right registers, memory
writes, flags, and control flow. At the cycle level, it must also take the right
amount of time and expose interrupts at the right boundaries. At the pixel level,
the video devices must fetch the right memory at the right moment, including
changes made partway through a field. At the analog edge, color artifacts, audio
mixing, cassette tones, and joystick comparators depend on signals that were not
digital abstractions in the original machine.

CoCoVM is instruction-granular and cycle-counted. Each completed MC6809
instruction reports the cycles it consumed. The machine advances cycle-driven
peripherals, groups the work into scanlines and fields, and renders a canonical
640 × 240 raster. Several paths go further: video can change by scanline, audio
events carry cycle positions, and the composite display models artifact color.
It is not a circuit simulator, however. Analog effects are deliberate models,
not solutions to the voltages in a schematic. Later chapters identify the places
where real-hardware behavior remains unverified.

This definition also explains why a BASIC prompt is a strong integration test.
The ROM reaches it only if instruction execution, reset vectors, address decode,
RAM, I/O registers, sync interrupts, and video memory all cooperate. It does not
prove every corner of any one part, but it proves that the parts speak to one
another.

## Five Crates, One Machine

CoCoVM is a Cargo workspace with five crates. Their dependency direction is as
important as their names: the reusable processors do not know about the Color
Computer, and the headless machine does not know about windows or host audio
devices.

![CoCoVM's crates and the dependencies between them](images/fig-03-01-crates.svg)
*Figure 3-1. CoCoVM's crates and the dependencies between them.*

`mc6809` implements the main processor. It is generic over a bus, so its tests
can connect it to a flat array rather than a whole machine. `tms7000` implements
the microcontroller inside the Speech/Sound Cartridge. The machine crate,
`coco-core`, depends on both processor crates and owns the SAM, GIME, PIAs,
memory, media controllers, audio sources, and other devices. `coco-egui` depends
on the core and supplies native windows, input, audio output, the debugger, the
virtual machine manager, and the MCP server. `cocovm-test-assets` is a
development-only helper that locates ROMs and fetches the separate disk-image
bundle used by some tests.

The boundaries also carry a licensing promise. `coco-core` and `coco-egui` are
GPL-3.0-or-later. The reusable `mc6809` core is MIT OR Apache-2.0, and `tms7000`
combines that choice with the BSD-3-Clause terms of the MAME code it ports.
`cocovm-test-assets` is permissively licensed because the CPU crates use it in
their test suites. Dependencies point from the GPL machine toward the
permissive cores, never the other way around. A project can therefore reuse a
processor without importing the desktop emulator or its license.

The workspace's development profile reinforces the boundary. Core dependencies
use optimization level 2 even during a development build, while the frontend
itself stays easy to debug. An entirely unoptimized running machine consumes a
host core merely trying to maintain its field rate. If you need to step through
a core crate, Cargo can override that one package's optimization level.

## The Headless Center

The first architectural decision in `DESIGN.md` is that the core must run
without a user interface. `coco-core` has no dependency on egui, a GPU backend,
an operating-system window, or an audio device. Constructing a `Machine` needs a
configuration and ROM bytes. Calling `run_field` advances it. The resulting
framebuffer is an ordinary byte vector.

That separation pays off in several directions at once. Integration tests boot
real ROMs and inspect memory or the framebuffer without arranging a display.
Examples inject binaries and write frames to files. The MCP layer can read the
same text screen, memory, registers, and pixels that the desktop uses. Performance
workloads can measure the core separately from rendering and window scheduling.
None of these is a special “test machine”; each drives the same `Machine` that the
application places behind a window.

Headless does not mean timeless or incomplete. The core produces audio samples,
but it does not open a speaker. It paints pixels, but it does not upload a
texture. It accepts keyboard and joystick state, but it does not decide which
host key or gamepad control supplies that state. Those are translations between
the host and the emulated machine, so they belong in `coco-egui`.

This boundary is useful when building another emulator. If the first way to
observe your machine requires a native event loop, every CPU test inherits that
event loop. If the core instead exposes state and accepts input as data, a GUI,
a command-line probe, a test, and a network control surface can all be peers.

## The First Load-Bearing Abstraction: `Bus`

A processor does not need to know what sits at `$FF20`. It only needs to read
and write a 16-bit address. The entire outside world appears to `mc6809` through
the `Bus` trait:

```rust,ignore
/// The CPU's view of the outside world.
///
/// `read` takes `&mut self` deliberately: reads can have side effects (PIA flags,
/// GIME status registers clear-on-read). See `DESIGN.md` §2a.
pub trait Bus {
    fn read(&mut self, addr: u16) -> u8;
    fn write(&mut self, addr: u16, val: u8);

    /// Big-endian 16-bit read (6809 is big-endian).
    fn read_u16(&mut self, addr: u16) -> u16 {
        let hi = self.read(addr) as u16;
        let lo = self.read(addr.wrapping_add(1)) as u16;
        (hi << 8) | lo
    }

    /// Big-endian 16-bit write.
    fn write_u16(&mut self, addr: u16, val: u16) {
        self.write(addr, (val >> 8) as u8);
        self.write(addr.wrapping_add(1), val as u8);
    }
}
```
*Listing 3-1. The CPU's interface to the machine (crates/mc6809/src/lib.rs, lines 29–49).*

The surprising detail is `&mut self` on `read`. A memory read sounds passive,
but an I/O read can be an action. Reading a PIA data register may clear an
interrupt flag; reading GIME interrupt status clears pending bits. A bus API
that promises immutable reads would lie about the hardware and eventually need
an escape hatch. CoCoVM puts the side effect in the type from the start.

The default methods also encode the MC6809's big-endian ordering once. A
16-bit read asks the bus for the high byte and then the low byte. These remain
two bus operations, so either address can still have device behavior.

For a processor unit test, the trait can be implemented by a 65,536-byte flat
array. In a running Color Computer, `SystemBus` implements it by decoding RAM,
ROM, the PIAs, the GIME, SAM strobes, cartridge space, and other devices. The
CPU core is the same in both cases. Rust monomorphizes the generic calls, so the
abstraction does not require a dynamic dispatch at every memory access.

## The Second: CPU Beside the World

The next problem is ownership. Executing an instruction mutates the CPU and,
through reads and writes, mutates the machine around it. A design in which
`Machine` itself implements `Bus` is tempting, but `self.cpu.step(&mut self)`
asks Rust to mutably borrow the CPU field and its containing value at the same
time.

CoCoVM makes the two borrows visibly disjoint. The CPU is one field. The bus is
everything else.

```rust,ignore
/// The whole emulated machine.
///
/// The CPU is one field and everything else lives in `bus`, so `cpu.step(&mut bus)`
/// borrows two disjoint fields without `Rc`/`RefCell` (`DESIGN.md` §2b).
#[derive(Serialize, Deserialize)]
pub struct Machine {
    pub cpu: MC6809,
    pub bus: crate::SystemBus,
    pub config: MachineConfig,
    // ...
}
```
*Listing 3-2. The ownership split at the center of the emulator (crates/coco-core/src/machine.rs, lines 75–84).*

![The Machine owns the CPU beside a bus that owns the emulated devices](images/fig-03-02-machine-and-bus.svg)
*Figure 3-2. The `Machine` owns the CPU beside a bus that owns the emulated devices.*

`SystemBus` is an owned tree. It holds RAM and the ROM connection, GIME, SAM,
both PIAs, keyboard and joystick state, cassette and serial paths, printers,
DriveWire, and a cartridge value that can contain another hierarchy such as a
Multi-Pak Interface. When the CPU executes, `self.cpu` and `self.bus` can be
borrowed separately. When a device needs RAM, the bus can split its own fields
the same way.

The alternative would be shared ownership and runtime borrow checking with
`Rc<RefCell<...>>`, or raw pointers and a set of safety rules outside the type
system. The plain ownership tree makes illegal overlapping access harder to
express, avoids runtime borrow failures in the hot path, and makes the state
serializable. It is less flexible in one narrow sense: cross-device connections
must be represented as signals or methods rather than arbitrary references.
That constraint is helpful because the original hardware also communicates
through explicit lines, registers, and clocks.

## Following One Instruction

The two abstractions become clearer if we follow a single instruction. Suppose
the CPU's program counter points at an instruction that stores a byte at `$FF20`,
the first register of PIA1. This is the route used for several real effects,
including the six-bit DAC and cassette output.

The MC6809 asks `Bus::read` for the opcode at the program counter. `SystemBus`
decides whether that address refers to RAM, a ROM window, or the fixed I/O page.
The CPU may ask for additional operand bytes, decode the addressing mode, and
perform the store with `Bus::write(0xFF20, value)`. From the processor's point of
view, all of those accesses look alike. It has no branch that says “if this is a
PIA.”

The bus does have that knowledge. Its I/O decoder routes `$FF20` to PIA1. The
meaning of the byte depends on the PIA's control register: it may program the
port's data-direction bits or update output pins. In data mode, the upper six
pins contribute a DAC value; other PIA and analog-mux signals decide whether
that value reaches the speaker, cassette output, or another path. The bus records
an audio-input transition at the current cycle position rather than immediately
asking a host speaker to play it.

The instruction returns after consuming its documented number of processor
cycles. `step_cpu_unit` advances the cartridge, cassette, bit-banger, joysticks,
and the bus cycle clock by that amount. This is an important division of labor:
the CPU owns the cycle count for instruction execution, while the machine uses
that count to advance devices that run alongside it. A peripheral does not need
to know which opcode happened, only how much emulated time passed and which bus
signals changed.

If the instruction crosses the current scanline's budget, `end_of_line` runs.
The audio path now reconstructs samples across the line from the transition it
recorded and the state at the line's left edge. Video paints the corresponding
scanline from the current device and memory state. Sync signals and the GIME
timer advance. These operations happen at a defined machine boundary, not when
the host happens to repaint its window.

After enough instructions and lines, the field completes. A headless caller can
inspect the framebuffer immediately or run another field. The desktop frontend
can upload it as a texture when its presentation schedule is due. An MCP request
can encode the same pixels as a PNG. None of those consumers changes how the
store to `$FF20` was executed.

Reads take the reverse route and demonstrate why the bus is mutable. If the
instruction reads a status register, the device computes the value from its
current pins and latches, returns it, and may clear an interrupt condition as
part of the same operation. The processor receives one byte; the rest of the
machine may have changed.

This walkthrough is the small version of the whole emulator. The CPU expresses
intent as bus cycles. The bus turns addresses into device actions. The machine
turns elapsed cycles into synchronized peripheral work. Host adapters translate
completed output into windows, speakers, files, tests, or protocol replies. When
you investigate a bug, asking which boundary first diverges is often more useful
than starting at the visible symptom.

## A Field from Top to Bottom

The CPU reports time in cycles, but the machine's outer rhythm is a video field.
An NTSC machine completes about 59.94 fields per second with 262 scanlines per
field. At the normal 894,886 Hz CPU rate, that gives roughly 57 CPU cycles per
line. A speed poke doubles the CPU budget; it does not make the television scan
twice as fast.

`run_field` repeatedly calls the instruction-granular primitive until one call
crosses the final scanline. At the start of each line, the core samples a cycle
budget. Instructions run until their accumulated cycles reach it. The final
instruction can overshoot—the processor does not stop in the middle of an
instruction—then the line trailer performs the synchronized work.

```rust,ignore
/// Run one video field's worth of emulation (`DESIGN.md` §4). Scanline-driven:
/// each line runs a CPU slice then pulses hsync/field-sync, which drive the CPU IRQ.
pub fn run_field(&mut self) {
    while !self.step_instruction().field_complete {}
}

/// Execute exactly one instruction (or one burned HALT* cycle): peripheral
/// ticks, interrupt servicing, and — when it crosses the line's cycle
/// budget — the per-line trailer, run before the next line's first
/// instruction.
pub fn step_instruction(&mut self) -> StepEvent {
    let lines = self.config.video.lines_per_field();
    loop {
        // Sample this line's budget once, at its start.
        if self.line_cycles_spent == 0 {
            self.line_budget = self.cycles_per_field() / lines;
        }
        // The `else` branch only guards a degenerate zero-budget line;
        // real timing always takes this branch.
        if self.line_cycles_spent < self.line_budget {
            let (cycles, was_instruction) = self.step_cpu_unit();
            // Saturating only as a backstop; `validate_restored_scheduler` is the guard.
            self.line_cycles_spent = self.line_cycles_spent.saturating_add(cycles);
            let kind = if was_instruction {
                StepKind::Instruction { cycles }
            } else {
                StepKind::HaltCycle
            };
            // A single CPU unit crosses at most one line boundary, so one trailer suffices.
            let field_complete = if self.line_cycles_spent >= self.line_budget {
                let done = self.end_of_line();
                self.line_cycles_spent = 0;
                done
            } else {
                false
            };
            return StepEvent {
                kind,
                field_complete,
            };
        }
        // Degenerate zero-budget line (never reached for real timing): run the trailer.
        let field_complete = self.end_of_line();
        self.line_cycles_spent = 0;
        if field_complete {
            return StepEvent {
                kind: StepKind::HaltCycle,
                field_complete: true,
            };
        }
    }
}
```
*Listing 3-3. A field is built from instruction steps and scanline boundaries (crates/coco-core/src/machine/run.rs, lines 9–61).*

The omitted code records whether the CPU retired an instruction or burned one
cycle while a cartridge held HALT*, then returns a `StepEvent`. The same primitive
powers debugger stepping without creating a second, less faithful execution
path.

At the end of a line, the bus receives horizontal sync and any field-sync edge.
The core paints that scanline, flushes its audio grid for the elapsed interval,
ticks the GIME timer, and advances the line number. At the last line it finishes
the field and wraps to line zero. Figure 3-3 shows that order. Chapter 8,
*Keeping Time*, follows every clock and interrupt in detail.

![One video field built from scanlines and CPU slices](images/fig-03-03-field-loop.svg)
*Figure 3-3. One video field is built from scanlines, CPU budgets, end-of-line work, rendering, and audio.*

There are three related kinds of time here, and confusing them causes subtle
bugs. *Core time* is deterministic: CPU cycles, scanlines, and fields advance
because emulated work advances. `SystemBus::cycle_clock` records cycles for
peripherals and cycle-positioned events. *Host time* lives in `coco-egui`, where
an `Instant`-based schedule decides when enough fields should be serviced and
when a host frame should be presented. A late host skips expired deadlines
rather than changing the emulated clock. *Audio time* is a sample stream. The
core emits an oversampled grid along each scanline; the frontend resamples and
feeds it to the rate chosen by the host audio device.

Keeping these domains separate is what permits deterministic tests. A headless
test can run ten fields as fast as the host permits and obtain the same machine
state. The desktop can pace those fields to real time. The audio callback can
consume samples at 44.1 or 48 kHz without redefining the Color Computer's CPU
clock.

## State Is an Architectural Choice

`Machine` derives `Serialize` and `Deserialize`, as do the CPU cores and the
serializable device state beneath `SystemBus`. This was chosen before save-state
files existed. Retrofitting serialization after a design accumulates shared
pointers, callbacks, open files, and hidden globals is difficult; serializing an
owned tree of plain state is routine.

Not everything should enter a snapshot. The framebuffer and graphics scratch
space are derived data. The pending audio buffer is output already on its way to
the host. ROM bytes are copyrighted inputs that the application can reattach.
Open files, serial endpoints, and host time sources belong to the host, not the
emulated instant. Such fields use `#[serde(skip)]`, and restore code rebuilds or
reconnects them.

```rust,ignore
/// Restore-time fixups for every `#[serde(skip)]` field after a snapshot
/// round-trip. The skipped framebuffer must be reallocated to the canvas
/// here, or the next painted line indexes out of bounds.
pub fn after_restore(&mut self) {
    self.bus.variant = self.config.variant;
    self.framebuffer.resize(FB_BYTES, 0);
    self.fb_width = FB_WIDTH;
    self.fb_height = FB_HEIGHT;
    self.bus.after_restore();
}
```
*Listing 3-4. Restore rebuilds state that was deliberately omitted (crates/coco-core/src/machine.rs, lines 225–234).*

This distinction is more precise than “serialize every field.” A save state
captures the information required to continue the emulated machine, plus media
identities needed to reconnect external bytes. It does not preserve disposable
rendering buffers or smuggle ROM images into the file. Chapter 22, *Save States*,
covers the snapshot envelope, validation, media reattachment, and compatibility
contract.

## Finding Your Way Around

The repository map mirrors the runtime layers. Start at the workspace root when
you are asking how pieces fit, then move inward:

![Map of the CoCoVM repository](images/fig-03-04-repository-map.svg)
*Figure 3-4. The repository separates runtime crates, integration tests, probes, performance evidence, and packaging.*

`crates/mc6809/src/lib.rs` defines the bus and processor surface; its other
modules divide addressing, arithmetic, branches, execution, registers, and the
stack. `crates/tms7000` follows the same reusable-core idea for the cartridge
microcontroller. In `crates/coco-core/src`, `machine.rs` and its `machine/`
submodules own orchestration, while `bus.rs` and `bus/` own address decoding and
signals. Device names usually lead directly to their module: `gime`, `pia`,
`sam`, `wd1773`, `cassette`, `drivewire`, and so on. `lib.rs` is the short index
of what the crate exposes.

The frontend is under `crates/coco-egui/src`. Its `app` code services running
machines; `manager` owns saved machine definitions and lifecycle; `audio`
connects samples to CPAL; `control` implements the MCP server; and `debugger`
provides the native debugging UI and remote operations. When a behavior crosses
the core/frontend boundary, look for the plain data operation in `coco-core`
before looking for the host adapter in `coco-egui`.

Unit tests live in sibling files named `_test.rs`, connected with `#[cfg(test)]`
and a `#[path = "..."]` module declaration. Larger black-box suites live in each
crate's `tests/` directory. The difference is practical: sibling tests can reach
private implementation details, while integration tests use the public crate as
another program would. Per-crate `examples/` directories contain probes, trace
tools, headless frame dumpers, and performance workloads; for example,
`crates/coco-core/examples/` holds most machine-level examples. `scripts/` and
`tools/` hold repository-level automation; `performance/` documents repeatable
scenarios and keeps dated results; `packaging/` contains operating-system
integration.

The map prevents a common wrong turn. If a problem is “the GIME status register
clears too early,” begin in the bus and GIME core code, not the debugger panel
that displays it. If it is “the window services too many fields after waking,”
begin in frontend scheduling, not `Machine::run_field`. The ownership boundary
is also a debugging boundary.

## Running and Reading the Tests

From the CoCoVM repository root, the normal checks are:

```sh
cargo test --workspace
cargo clippy --workspace --all-targets
cargo fmt --all -- --check
```

The test suite has two categories of external input. Synthetic tests construct
their bytes in the test and run anywhere. Hardware-level boot and media tests
may need copyrighted ROMs or disk images, which are not stored in the repository.
The `cocovm-test-assets` crate locates installed ROMs and fetches a separate test
bundle for eligible disk assets. Many integration tests print a skip message and
return when their required assets are absent. The CoCo 3 boot smoke tests are an
exception: they require `coco3.rom`. Setting `COCOVM_TEST_ASSETS_URL` to an empty
value prevents an automatic bundle download.

A passing workspace run therefore tells you which environment it ran in only if
you also read its skip messages. This is not a reason to weaken the asset-backed
tests: a synthetic ROM cannot prove that the real BASIC ROM reaches its prompt,
and a fake disk cannot exercise the same controller path as a boot image. It is
a reason to keep the fast synthetic layer broad and to make external prerequisites
explicit.

The performance tree follows the same discipline. Core and native scenarios use
named, reproducible workloads; results record host and build metadata; and the
documentation states what each counter cannot establish. GPU timing and
input-to-photon latency, for example, require native profiling rather than an
inference from CPU-side texture counters. Chapter 26, *Performance*, returns to
those measurements.

## How This Book Reads the Code

All listings in this book refer to CoCoVM commit `c0d4ca7`, dated December 25,
2026, with workspace version 0.9.0 plus unreleased changes. A caption gives the
path and 1-based line range at that revision. An ellipsis comment marks omitted
code; the remaining lines are verbatim. The prose may describe a smaller idea
than the surrounding function, so use the caption to read the complete context.

The pin matters because an emulator is a moving argument about hardware. A
timing constant can be corrected, a device can gain a missing branch, or a
module can be split without making an older explanation dishonest. Holding one
revision steady lets the chapters agree with one another. Where a source comment
labels behavior unverified or names a known gap, the text preserves that
qualification.

We now have the whole shape: processors talk through a mutable bus; the CPU sits
beside an owned tree of devices; instructions accumulate into scanlines and
fields; host pacing and audio consumption remain outside deterministic core time;
and serializable state makes the machine stoppable and inspectable. The next
three chapters move into the first box at the bottom of Figure 3-1: the MC6809E,
its programmer's model, its implementation, and the evidence that lets the rest
of the emulator trust it.
