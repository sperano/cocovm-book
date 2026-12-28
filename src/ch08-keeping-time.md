# Keeping Time: Clocks, Scanlines, and Interrupts

A Color Computer can sit in a two-byte branch forever and still keep time. The cursor blinks, the keyboard wakes it, and the display begins another field. The processor is not watching a host clock while it waits. Signals outside the MC6809E mark horizontal lines and vertical fields, the PIAs turn selected edges into interrupt requests, and the processor leaves its loop to do the work.

That quiet prompt exposes the central timing problem in an emulator. Running the right instructions is not enough. They must run in the right relationship to a beam, a timer, cartridges, and one another. A speed poke changes how much processor work fits beside one scanline, but it does not accelerate the television. A debugger may stop after any instruction, yet resume into exactly the same line. A disk controller may hold HALT* low, then depend on one final instruction running before its completion interrupt is accepted.

CoCoVM makes the scanline its unit of coordination. CPU instructions consume a budget for the current line. Crossing that budget causes a fixed trailer: sync signals, video, audio, timer work, and finally the move to the next line. The scheduler keeps enough state to stop and resume between any two instructions. By following it, you can account for every clock in a field and see how a device edge becomes IRQ or FIRQ at the processor.

## One Crystal, Several Clocks

The NTSC machine begins with a 28.636363 MHz master crystal. Dividing by eight produces the 3.579545 MHz color subcarrier-class clock used by video and by the GIME timer's fast source. Dividing by 32 produces the normal CPU clock, represented in CoCoVM as 894,886 Hz. The high-speed setting changes the CPU division to 16, about 1.79 MHz, while the video-derived clocks keep their rate.

![The master crystal is divided into fixed video and timer clocks and a selectable CPU clock.](images/fig-08-01-clock-tree.svg)
*Figure 8-1. The master crystal is divided into fixed video and timer clocks and a selectable CPU clock.*

This separation explains double speed. It gives the MC6809E roughly twice as many cycles during a line; it does not give the field twice as many lines. A fixed-clock GIME timer also does not double with the processor. At normal CPU speed its fast input advances four ticks per CPU cycle. At double speed it advances two. Both ratios describe the same 3.579545 MHz input.

```rust,ignore
/// NTSC CPU clock at normal speed: the 28.636363 MHz crystal / 32 (MAME
/// `coco3.cpp`). The SAM R1 bit doubles it (crystal / 16, ~1.79 MHz).
// ...
pub(crate) const CPU_HZ: f64 = 894_886.0;
/// CPU clock under the double-speed poke (GIME R1 / SAM R1).
pub(crate) const FAST_CPU_HZ: f64 = CPU_HZ * 2.0;

/// GIME timer input clocks per normal-speed CPU cycle with INIT1 TINS=1. The
/// fast timer clock is 3.579545 MHz (279.365 ns — verified against MAME
/// `gime.cpp`; SEB's "70 ns" is wrong), exactly 4× the 0.89 MHz CPU clock —
/// and 2× the double-speed CPU clock, since the timer runs off the fixed
/// video crystal and ignores the CPU rate. With TINS=0 the input is the
/// ~63.5 µs horizontal sync: one tick per scanline.
const FAST_TIMER_TICKS_PER_CPU_CYCLE: u32 = 4;
```
*Listing 8-1. CoCoVM derives CPU and GIME timer rates from fixed clocks (crates/coco-core/src/machine.rs, lines 34–49).*

The clock tree is an electrical relationship. The run loop is a coarser model with nominal field rates, whole-cycle budgets, and instruction-boundary overshoot. It preserves the important rates and ordering without claiming sub-cycle placement for every transition.

It also prevents a common emulator shortcut: deriving every peripheral from
the CPU clock. That appears convenient because the CPU already returns a cycle
count. It becomes wrong as soon as R1 changes. A peripheral connected to the
master crystal must keep the same real-time rate while the number of CPU cycles
beside it doubles. CoCoVM expresses that relationship explicitly for the GIME
timer. Other devices can choose the timebase that matches their wiring rather
than inheriting CPU speed by accident.

The horizontal cadence is another derived boundary. A television line lasts
about 63.5 microseconds, long enough for roughly 57 normal-speed CPU cycles.
The color clock turns many times within that line, and the master crystal more
often still. CoCoVM does not simulate those oscillator edges. It schedules one
line-sized CPU slice and applies the visible consequences at its end. That is
why the model is called scanline-stepped rather than cycle-exact video.

## A Field Is a Budget

`VideoStandard` describes the physical standard selected when the machine is constructed. NTSC has 262 lines at a nominal 59.94 fields per second. PAL has 312 lines at 50 fields per second. Their horizontal cadences are about 15.7 kHz and 15.6 kHz. The GIME's 50/60 Hz mode bit is a video mode within that standard; it does not replace the machine's crystal.

The run loop computes cycles in a field by dividing the selected CPU rate by the field rate, truncating to a whole number, then divides by the line count. At normal NTSC speed the two integer divisions produce 56 cycles per line. The hardware-scale summary is “about 57,” but 56 is the actual budget in this pinned implementation. The final instruction may overshoot it. Double speed produces 113 cycles; PAL normal speed produces 57.

| Standard and CPU rate | Field calculation | Stored line budget |
| --- | ---: | ---: |
| NTSC normal | `floor(894,886 / 59.94) = 14,929` | `14,929 / 262 = 56` |
| NTSC fast | `floor(1,789,772 / 59.94) = 29,859` | `29,859 / 262 = 113` |
| PAL normal | `floor(894,886 / 50) = 17,897` | `17,897 / 312 = 57` |
| PAL fast | `floor(1,789,772 / 50) = 35,795` | `35,795 / 312 = 114` |

Integer truncation happens twice. Multiplying 56 by 262 gives 14,672, less
than the intermediate NTSC field count. Instruction overshoot adds some cycles
back, but not according to a feedback controller that targets exactly 14,929.
The tests therefore verify a speed ratio and event ordering, not an exact
cycle total for every field. This distinction matters when comparing traces:
the model's scanline boundary is authoritative for CoCoVM even where it is not
a claim about the beam's exact phase on hardware.

This is an accounting rule, not 262 independent alarms. CoCoVM samples the current speed at the beginning of a line and saves its budget. Instructions spend it until one reaches or crosses the limit. A speed write in the middle of a line therefore changes the next line.

Field sync is located by line number. On NTSC CoCo 1 and 2 machines the modeled falling edge is line 216; on the CoCo 3 it is line 244. The rising edge is line 248. CoCoVM places both PAL edges on the last line as an explicit fallback. The comments mark those offsets unverified, and configuration rejects PAL for the CoCo 1 and 2.

![An NTSC field has 262 modeled lines, with different field-sync falling edges for the CoCo 1/2 and CoCo 3.](images/fig-08-02-ntsc-field.svg)
*Figure 8-2. An NTSC field has 262 modeled lines, with different field-sync falling edges for the CoCo 1/2 and CoCo 3.*

The framebuffer is 240 rows high, while a field contains 262 timing lines. Those are different coordinates. The default active body occupies canvas rows 25 through 216; sync and blanking still consume field time. Later video chapters refine how timing lines paint canvas rows. The scheduler needs only the current field line and the signal edges.

## A Scheduler You Can Put Down

[Chapter 3, *The Shape of an Emulator*](ch03-the-shape-of-an-emulator.md) introduced `run_field`. Its implementation loops around `step_instruction` until one call reports field completion. A desktop frame, headless test, MCP command, and debugger therefore advance the same peripheral and interrupt machinery.

One call retires one instruction or burns one HALT* cycle. `StepEvent` reports which happened and whether the call also crossed a field boundary. Those answers are independent: an instruction can finish the last line, so a debugger needs both its trace event and its “one field” stop condition.

![Persistent counters let one instruction step cross a scanline or field boundary without a second execution path.](images/fig-08-03-run-loop.svg)
*Figure 8-3. Persistent counters let one instruction step cross a scanline or field boundary without a second execution path.*

The line number, spent cycles, and sampled budget live in `Machine`, rather than as locals in `run_field`. That hoisting makes execution resumable halfway through a line. After a call, the scheduler is either partway through a line with spent cycles below the budget, or at the start of a new line with spent cycles reset. Snapshot restore validates those invariants.

The scheduler never splits an instruction. If 55 cycles are spent against a budget of 56 and the next instruction takes five, the trailer runs after 60. The overshoot is not carried into the next line. This is a model choice, not a claim that the physical beam waits for the CPU.

The public event makes this state useful without exposing its counters. A
debugger that asks for one instruction stops after the returned CPU action,
even if the call also rendered the final line. A command that asks for one
scanline repeats instruction steps until `current_scanline()` changes. A
field runner watches `field_complete`. All three stop conditions observe the
same work rather than maintaining parallel “debug” and “fast” loops.

Serialization raises one more requirement. A snapshot may be taken after an
instruction in the middle of a line. Restoring only the line number would
repeat the line's early cycles; restoring spent cycles without the sampled
budget could reinterpret them under a speed latch changed during that line.
The three fields belong together. Validation rejects a line outside the
configured field, a sampled budget above the maximum plausible budget, or
nonzero spent cycles that are not below that budget. Resumability is therefore
part of saved machine state, not frontend bookkeeping.

## What Happens at the Right Edge

Crossing the budget calls `end_of_line` before the next instruction. It pulses horizontal sync, applies either field-sync edge due on this line, renders the scanline, flushes audio, ticks the GIME timer, then advances the line. At field end it wraps to zero and finishes field rendering. Interrupts raised during the trailer become visible at the next CPU boundary.

```rust,ignore
pub(super) fn end_of_line(&mut self) -> bool {
    let lines = self.config.video.lines_per_field();
    let fs_falling_line = self.config.video.fs_falling_line(self.config.variant);
    let fs_rising_line = self.config.video.fs_rising_line(self.config.variant);
    self.bus.hsync();
    if self.line == fs_falling_line {
        self.bus.fs_falling();
    }
    if self.line == fs_rising_line {
        self.bus.fs_rising();
    }
    self.render_scanline();
    // Render this line's audio to the oversampled stereo grid; self-caps
    // when nothing drains it.
    if self.audio_buffer.len() >= super::AUDIO_BUFFER_CAP {
        self.audio_buffer.clear();
    }
    self.flush_line_audio();
    // GIME interval timer: TINS=1 counts a fixed clock, TINS=0 counts hsyncs.
    // No such timer exists on CoCo 1/2 — the GIME stays inert there.
    if self.config.variant == MachineVariant::Coco3 {
        let ticks = if self.bus.gime.timer_is_fast() {
            let per_cycle =
                FAST_TIMER_TICKS_PER_CPU_CYCLE / if self.bus.gime.cpu_fast { 2 } else { 1 };
            self.line_budget * per_cycle
        } else {
            1
        };
        self.bus.gime.tick_timer(ticks);
    }
    // ...
```
*Listing 8-2. The line trailer applies sync, rendering, audio, and timer work in a fixed order (crates/coco-core/src/machine/run.rs, lines 99–128, excerpted).*

Audio buffering caps itself when a headless run never drains samples. The GIME timer runs only on the CoCo 3, using one tick for the line source or ticks derived from the saved line budget for the fast source. Chapter 13, *Making Noise*, follows the audio grid.

Per-line rendering gives writes a visible boundary. A border or palette write after line 99 can change line 100 onward while completed rows remain. Field-latched state, such as the GIME video base, waits for the next field. `tests/scanline_split.rs` covers both rules and drives a border split from emulated ROM through a timer FIRQ.

The order also explains why a newly raised horizontal interrupt cannot affect
the scanline that raised it. `hsync` sets a flag at the trailer. Rendering for
that line follows immediately, with no intervening CPU instruction. The CPU
can accept the request at the beginning of the next unit and change a register
before the next line is painted. A raster effect written for this model should
reason in those boundaries: event on one trailer, handler during the following
line's budget, visible write on the next scanline not yet rendered.

## From a Sync Edge to the Processor

Horizontal sync pulses PIA0 CA1; field sync drives PIA0 CB1. Each PIA side has a flag, edge selection, and enable. A matching transition sets the flag, and an enabled flag asserts the PIA output. Reading the relevant data register clears its interrupt flags.

On the CoCo 3, the GIME observes timer, horizontal border, vertical border, serial EI2, keyboard EI1, and cartridge EI0. IRQENR and FIRQENR independently choose which source edges latch for each output. INIT0 IEN and FEN are master gates. Reading a status register returns and clears its pending bits. Disabling a source also drops its pending bit; an edge while disabled is not saved.

![Legacy PIA outputs and gated GIME outputs are wired together at the CPU interrupt lines.](images/fig-08-04-interrupt-paths.svg)
*Figure 8-4. Legacy PIA outputs and gated GIME outputs are wired together at the CPU interrupt lines.*

PIA0 and the GIME are ORed at IRQ; PIA1 and the GIME are ORed at FIRQ. This is the software truth table for active-low physical signals. Clearing one source does not release the CPU line while the other remains asserted.

```rust,ignore
pub fn write_irq_enable(&mut self, val: u8) {
    self.irq_pending &= val;
    self.irq_enable = val & intr::SOURCE_MASK;
}

// ...

pub fn read_irq_status(&mut self) -> u8 {
    std::mem::take(&mut self.irq_pending)
}

// ...

pub fn raise(&mut self, source: u8) {
    self.irq_pending |= source & self.irq_enable;
    self.firq_pending |= source & self.firq_enable;
}

pub fn irq_asserted(&self) -> bool {
    self.init0 & init0::IEN != 0 && self.irq_pending != 0
}

pub fn firq_asserted(&self) -> bool {
    self.init0 & init0::FEN != 0 && self.firq_pending != 0
}
```
*Listing 8-3. Enables decide what latches, while INIT0 gates pending sets onto CPU lines (crates/coco-core/src/gime.rs, lines 308–348, excerpted).*

Keyboard and cartridge inputs are sampled and edge-detected. At hsync, CoCoVM samples the keyboard rows; a newly low row raises EI1, while a held key does not raise a new edge every line. Joystick fire buttons share those inputs. Ordinary CART* changes are polled per instruction so latency is not quantized to scanlines.

The horizontal pulse itself is compressed. Source comments describe a
hardware pulse lasting 16 of 228 pixel clocks. CoCoVM has no sub-scanline
position for those edges, so it drives PIA0 CA1 low and high back to back in
`hsync`. The PIA still sees one matching edge according to its configured
polarity. The GIME HBORD source is hardwired to the falling edge and is raised
once per line. Field sync is less compressed because its falling and rising
edges occupy different modeled line numbers.

An interrupt service routine must acknowledge the path that requested it.
Reading GIME IRQ status clears GIME IRQ pending bits, but it does not clear a
PIA0 flag. Reading a PIA data register clears that PIA side's flags, but not
GIME status. Because the outputs converge only at the processor pin, software
cannot infer the source merely from “IRQ is active.” It inspects and
acknowledges the controllers it enabled. If both remain active, servicing one
still leaves the line asserted for the other.

Project traces find IEN and FEN clear at the stock CoCo 3 BASIC prompt. The ROM therefore uses the legacy path: field sync on PIA0 CB1 breaks its idle branch, and horizontal sync reaches PIA0 CA1. `tests/alive.rs` boots the real ROM and verifies that field execution reaches the banner and `OK` prompt. The GIME controller augments compatibility wiring rather than replacing it.

[Chapter 4, *The MC6809 Programmer's Model*](ch04-the-mc6809-programmers-model.md) shows the stack frames, and [Chapter 5, *Building the CPU Core*](ch05-building-the-cpu-core.md) shows CPU acceptance. Here the concern ends at assertion: which machine event reaches which line, and when.

## Twelve Bits and Two Ways to Count

The GIME timer has a 12-bit value split across `$FF94` and `$FF95`; only the low nibble of `$FF94` participates. Writing either byte restarts the live count. Zero inhibits it. The modeled 1986 GIME counts the programmed value plus two input clocks; comments note that the 1987 revision uses another offset.

INIT1 TINS selects the input. Clear selects one tick per line, roughly every 63.5 microseconds. Set selects 3.579545 MHz, a 279.365-nanosecond period. A popular reference gives 70 nanoseconds. CoCoVM rejects that figure based on MAME's `gime.cpp`; the fourfold difference is large enough to make blink and scheduling visibly wrong.

![TINS selects a fixed fast clock or one tick per scanline for the GIME's 12-bit countdown.](images/fig-08-05-gime-timer.svg)
*Figure 8-5. TINS selects a fixed fast clock or one tick per scanline for the GIME's 12-bit countdown.*

Underflow raises TMR, toggles blink, and reloads. Batched ticks may span multiple periods, so the implementation loops. Two underflows toggle blink twice and restore its prior phase even though TMR remains one latched bit.

```rust,ignore
fn restart_timer(&mut self) {
    self.timer_count = if self.timer_reload == 0 {
        0
    } else {
        self.timer_reload + TIMER_RELOAD_OFFSET
    };
}

// ...

pub fn tick_timer(&mut self, ticks: u32) {
    if self.timer_reload == 0 {
        return;
    }
    let mut remaining = ticks;
    while remaining >= u32::from(self.timer_count) {
        remaining -= u32::from(self.timer_count);
        self.blink_state = !self.blink_state;
        self.raise(intr::TMR);
        self.restart_timer();
    }
    self.timer_count -= remaining as u16;
}
```
*Listing 8-4. Timer underflow raises TMR, toggles blink, and reloads for every elapsed period (crates/coco-core/src/gime.rs, lines 363–393, excerpted).*

The real ROM supplies an integration check. Cold start writes `$FF` to both timer bytes with TINS clear, producing `$FFF`. With the offset, the period is 4,097 scanlines, about sixteen NTSC fields. A test runs 120 fields at the prompt and sees blink toggle repeatedly. Unit tests separately cover byte restart, reload offset, zero inhibition, exact underflow, multiple periods, and clear-on-read status.

Programming order is observable because either timer-byte write restarts the
count. To load `$123`, software may write `$01` to `$FF94` and then
`$23` to `$FF95`; the first write briefly restarts using the old low byte,
and the second restarts with the complete value. No CPU instruction can observe
a partial decrement between consecutive writes because timer advancement is
batched at line boundaries. Once loaded, the modeled 1986 counter expires after
`$123 + 2` selected ticks.

The fast source presents another batching detail. At each line trailer CoCoVM
multiplies the sampled line budget by four when the live speed latch is normal
or two when it is fast. A mid-line speed write therefore uses the old budget
and the new multiplier for the transition line. The scheduler does not replay a
timer edge after each individual oscillator tick.
`tick_timer` nevertheless handles every underflow within that batch, so blink
phase remains correct when a small reload expires many times in one line.
Interrupt status is a latch, not a count: several TMR events before a status
read still produce the single TMR bit.

## HALT* Does Not Stop the World

HALT* is not an interrupt request. A cartridge can hold the CPU bus, and the FD-502 does so during sector transfer. CoCoVM then burns one cycle at a time. CPU registers do not advance, but timed devices, the bus clock, line budget, and eventually the scanline trailer continue.

Release has a subtle rule: the first instruction after HALT* must execute before pending NMI, FIRQ, or IRQ is serviced. `prev_halted` recognizes that boundary. On release the scheduler steps once without polling; the following unit resumes normal interrupt service.

```rust,ignore
let (cycles, was_instruction) = if self.bus.halt_asserted() {
    self.prev_halted = true;
    (1, false)
} else {
    let cycles_before = self.cpu.cycles;
    // Coming straight out of HALT, run one instruction before acknowledging interrupts.
    if !self.prev_halted {
        self.bus.poll_cart_interrupt();
        if self.bus.take_nmi() {
            self.cpu.nmi(&mut self.bus);
        }
        self.service_interrupts();
    }
    self.prev_halted = false;
    self.cpu.step(&mut self.bus);
    let elapsed = self.cpu.cycles - cycles_before;
    let cycles = u32::try_from(elapsed).expect("one CPU unit must fit in u32 cycles");
    (cycles, true)
};
```
*Listing 8-5. A released HALT* permits one instruction before pending interrupts are accepted (crates/coco-core/src/machine/run.rs, lines 68–86).*

This protects data. The FD-502 can release HALT* as the final byte appears and assert completion NMI, while disk code still needs the instruction that consumes that byte. Servicing NMI first loses it. `tests/halt.rs` proves the CPU stops while cartridge time advances and NMI arrives once after release. The FDC regression checks nonzero data across sector boundaries where the old ordering lost the last byte. Chapter 16, *Floppy Disks*, follows the full handshake.

## Two Famous Pokes, Three Models

`POKE 65495,0` writes `$FFD7`, the R0-set strobe; `POKE 65497,0` writes `$FFD9`, R1-set. The data byte is irrelevant. On physical CoCo 1 and 2 hardware, R0 is address-dependent while R1 selects unconditional double speed. CoCoVM currently treats either as global fast on those variants. The source marks this known gap, matching MAME's simplification.

On the CoCo 3, `$FFD9` sets the compatible R1 latch and `$FFD8` clears it. R0's `$FFD6`/`$FFD7` pair is inert. Thus the two familiar decimal pokes do not have one family-wide meaning.

The effect waits for the next line because the scheduler already committed the
current line's budget. A `POKE 65497,0` instruction itself completes under
the old budget. Per-instruction devices see the new `cpu_fast` state after
the write, while the remaining accounting boundary changes at line start.
This makes speed switching deterministic without asking the scheduler to
divide an instruction or retroactively resize cycles already spent.

`tests/speed.rs` checks those latches, parks the CPU on `BRA *`, and compares a slow field with a fast one. The accepted ratio is 1.9 through 2.1: wide enough for instruction overshoot, narrow enough to catch a scheduler that changes video cadence rather than CPU budget.

## Host Time Owes Fields

Nothing in the core waits for 16.68 milliseconds. A headless test can execute a thousand fields as fast as possible and get deterministic state. Real-time pacing belongs to `coco-egui`.

The frontend clamps elapsed host time and adds `elapsed × field_rate` to fractional *field debt*. It runs the whole fields owed, carries the fraction, and caps work per update. A 120 Hz display alternates between owing zero and one field rather than doubling the CoCo. Pausing, restoring, or hitting a breakpoint resets debt, so stopped time is not replayed as a burst. Chapter 20, *The Frontend*, covers this pacing in detail.

Crystal clocks govern modeled devices. Scanline budgets coordinate them deterministically. Host time decides how many complete fields to request now. Mixing those scales would make tests depend on machine load and speed pokes depend on monitor refresh.

## Checking the Heartbeat

`tests/step_fidelity.rs` proves raw CPU steps advance neither scanline nor timer, while `step_instruction` advances both and completes a field. `tests/speed.rs` checks the ratio. `tests/halt.rs` checks stopped CPU state, continuing cartridge time, and deferred NMI. `tests/gime_irq.rs` checks latches, gates, timer branches, and keyboard edges with exact bits.

The raster-split test is the broad case. Emulated ROM programs the slow timer and enables FIRQ. Its handler reads status, changes the border, disables further timer FIRQs, and returns. The framebuffer must contain exactly one transition near the programmed line. That connects execution, reload offset, scanline ticking, FIRQ, clear-on-read status, register writes, and rendering.

The test allows the transition within a small range rather than demanding one
pixel row. The timer expires on a line trailer; the CPU accepts FIRQ at an
instruction boundary; the handler then spends instructions before writing the
border. That bounded latency is the behavior under test. An assertion on a
single row would confuse a scanline-driven contract with sub-instruction video
timing the emulator does not claim.

Smaller tests make failures local. The GIME suite first enables one source,
raises an edge, reads the exact status byte, then proves a second read returns
zero. Another case raises while disabled and expects no later pending bit.
Timer cases stop one tick before underflow and require zero status, then apply
the final tick and require TMR. The speed test uses a ratio rather than
nonzero cycle counts. These assertions distinguish plausible wrong models:
level-triggering a held key, remembering disabled edges, clearing the wrong
controller, or tying the fixed timer to CPU speed.

Limits remain explicit: PAL sync offsets are unverified; sync has scanline rather than sub-scanline resolution; instruction overshoot is not carried forward; CoCo 1/2 R0 timing is global rather than address-dependent. These are boundaries of the model, not missing hardware facts to infer.

The blinking prompt now has a complete path. A crystal supplies clocks. Instructions spend a line budget. The trailer changes sync signals. PIA flags or GIME latches assert a processor line. The ROM leaves its idle loop, works, and returns. Because the scheduler retains its place, the same path survives a debugger stop between any two instructions.

The next chapter opens the PIAs themselves. Their flags are only one part of the job: the same pins scan the keyboard, compare joystick voltages, drive cassette and serial signals, and connect the machine's loose logic. Time tells us when those lines change. Chapter 9, *The PIAs*, shows what they mean.
