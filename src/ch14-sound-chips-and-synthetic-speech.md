# Sound Chips and Synthetic Speech

The CoCo's built-in audio hardware stops when its processor stops feeding it. Insert a Games Master Cartridge, however, and three square waves and a noise source continue after the MC6809E returns to drawing the game. Insert a Sound/Speech Cartridge and the machine gains another programmable sound generator, a speech processor, 2 KiB of RAM, and an entire second computer whose firmware accepts English text.

These cartridges change the emulation problem. A DAC latch can be sampled as state, but an oscillator has phase and must advance with time. The Sound/Speech Cartridge adds two more clocks, a byte-level handshake, signals shared across an eight-bit microcontroller's ports, and a speech filter whose program counter advances in *bits*. The host sees two registers. Behind them is a small multiprocessing system.

By the end of this chapter, you can follow a note from a PSG register to an audio sample, explain why `$FF41` cannot safely belong to two devices at once, trace a host byte through the Sound/Speech Cartridge's TMS7040 firmware, and follow an allophone through the SP0256's microsequencer and lattice filter. You will also see why CoCoVM executes the firmware instead of replacing it with a command parser, and how tests verify a voice without requiring a loudspeaker.

## Counters That Make Music

A *programmable sound generator*, or PSG, replaces a CPU-timed waveform with counters driven by their own clock. Software writes a period and an amplitude; the chip keeps toggling. This saves processor time and, more importantly for an emulator, creates state that evolves between bus writes.

The SN76489A in the Games Master Cartridge has three tone channels and one noise channel. Each tone channel consists of a ten-bit period register, a down-counter, and a flip-flop. When the counter expires, it reloads and inverts the output. The period therefore measures half of the square wave: two expirations make one complete cycle. A period written as zero means `$400`, not silence.

Each of the four channels has a four-bit attenuation control. Code 0 is loudest, each following code reduces amplitude by 2 dB, and code 15 is exactly silent. CoCoVM builds the sixteen values as a lookup table and gives each channel one quarter of full scale, so four loud channels sum to 1.0.

![A PSG tone channel divides the chip clock with a counter, toggles a flip-flop, and scales the result through an attenuator.](images/fig-14-01-psg-channel.svg)
*Figure 14-1. A PSG tone channel divides the chip clock with a counter, toggles a flip-flop, and scales the result through an attenuator.*

The chip's 4 MHz crystal becomes a 250 kHz counter clock after division by 16. If a tone register contains *N*, its square-wave frequency is therefore `250,000 / (2N)` hertz. This description is more useful to an emulator than a table of musical notes: it identifies the clock, the state transition, and the instant at which phase changes.

The single write port uses two byte forms. A LATCH/DATA byte has bit 7 set; bits 6–4 select one of eight registers and the low nibble supplies data. A following DATA-only byte has bit 7 clear and continues the last selected register. Tone periods use both bytes for ten bits. Volume and noise controls need only the low nibble.

```rust,ignore
pub fn write(&mut self, data: u8) {
    let low_nibble = u16::from(data & 0x0F);
    let r = if data & LATCH_FLAG != 0 {
        let r = usize::from((data >> 4) & 0x07);
        self.last_reg = r;
        self.regs[r] = (self.regs[r] & 0x3F0) | low_nibble;
        r
    } else {
        let r = self.last_reg;
        if r.is_multiple_of(2) && r != REG_NOISE_CTRL {
            // Tone period: upper 6 of the 10 bits.
            self.regs[r] = (self.regs[r] & 0x00F) | (u16::from(data & 0x3F) << 4);
        } else {
            self.regs[r] = (self.regs[r] & 0x3F0) | low_nibble;
        }
        r
    };
    // ...
}
```
*Listing 14-1. LATCH/DATA and DATA-only bytes update the SN76489A's selected register (crates/coco-core/src/sn76489.rs, lines 150–166).*

The noise channel replaces the flip-flop with a linear-feedback shift register. Two control bits select fixed shift rates or a rate derived from tone channel 2. Another bit selects periodic or white noise. Writing the noise-control register reseeds the shift register, making the resulting sequence deterministic. CoCoVM implements the SN76489**A** constants: a 17-bit feedback mask, taps `$04` and `$08`, and non-inverted output. The source comment records MAME's white-noise, phase, and periodic-noise verification for that variant and warns that the plain SN76489 uses different constants.

The AY-3-8913 in the Sound/Speech Cartridge begins with the same ingredients but exposes them differently. It has sixteen addressable register numbers, although only R0 through R13 affect this package. R14 and R15 belong to the I/O ports found on an AY-3-8910; the 8913 has no such pins, so CoCoVM stores writes but gives them no external effect.

Pairs R0/R1, R2/R3, and R4/R5 hold twelve-bit tone periods. R6 holds a five-bit noise period. R7 is a mixer: bits 0–2 disable tone A, B, or C, and bits 3–5 disable noise for those channels. The disable sense matters. When both sources are disabled, the gate is a constant one rather than zero; the volume stage still determines the output.

R8 through R10 select a fixed four-bit volume or the shared envelope generator. R11 and R12 set the envelope period, and R13 selects a shape. The shape bits combine continue, attack, alternate, and hold behavior, producing ramps, repeating sawtooths, and triangles without CPU intervention. The AY advances tone, noise, and envelope counters once per eight master clocks. On the cartridge its master clock is twice the CoCo E-clock.

The AY's volume steps are not linear. CoCoVM derives a sixteen-entry table from the resistor values used by MAME's AY model, normalizes level 0 to 0.0 and level 15 to 1.0, and applies it after tone/noise gating. One deliberate approximation remains: a real chip combines three channels through a shared resistor network, so their interaction is nonlinear. MAME can use a three-dimensional mixing table. CoCoVM instead sums the three individually converted levels and divides by three. The result preserves a stable full-scale range and suits cartridge music, but it is not bit-accurate against an analyzer capture.

That limitation illustrates a useful boundary. The counter widths, clock division, LFSR, envelope state, and register masks are digital behavior and are modeled explicitly. The final analog interaction is documented as an approximation rather than hidden behind plausible output.

## The Games Master Cartridge

The Games Master Cartridge combines a bank-switched ROM Pak with the SN76489A. `$FF40` chooses the ROM bank. `$FF41` is the PSG's write-only command port. Reads return the I/O window's open-bus value; there is no sound-register readback.

```rust,ignore
fn write(&mut self, addr: u16, val: u8) {
    match addr {
        GMC_PSG_REG => self.psg.write(val),
        _ => self.rom.write(addr, val),
    }
}

// ...

fn generator_sample(&mut self, dt: f64) -> (f32, f32) {
    let level = self.psg.sample(dt);
    (level, level)
}

/// Only the bank latch resets — the SN76489A has no reset pin, so the
/// PSG plays on through a warm reset until software reprograms it, as on
/// the real cartridge.
fn reset(&mut self) {
    self.rom.reset();
}
```
*Listing 14-2. The GMC routes `$FF41` to its PSG, emits centered mono, and leaves the chip running across a warm reset (crates/coco-core/src/cart/gmc.rs, lines 68–89).*

The reset behavior is easy to miss. The SN76489A has no reset pin on this board, so a machine reset resets the ROM bank latch but not the PSG. A sustained note can therefore continue until software programs silence. At power-on, all four attenuation registers contain zero, their loudest value, so software normally initializes the chip before exposing its output.

CoCoVM mixes the GMC's result as an autonomous generator. [Chapter 13, *Making Noise*](ch13-making-noise.md) showed that generator sources advance once per internal audio-grid slot, even without a CPU register write. The PSG carries fractional clock ticks between samples, preserving pitch when the audio grid and 4 MHz crystal do not divide evenly.

The cartridge's routing contains a known hardware uncertainty. MAME sends the PSG directly to a speaker device and leaves its ordinary cartridge-sound mux input unimplemented. Lacking an independent schematic that settles the physical SND-pin wiring, CoCoVM keeps that behavior and makes the GMC audible independently of SNDEN. This is a stated reference choice, not a claim that the real analog path has been measured.

There is also a digital collision: DriveWire's Becker port uses `$FF41` as its status register and `$FF42` as its data register. When Becker support is enabled, its decoding takes precedence and swallows writes to `$FF41`, shadowing the PSG. CoCoVM preserves that bus ordering and prevents both devices from being enabled in the user interface. Letting both consume the byte would invent hardware behavior and make software results depend on an emulator-only fan-out.

## A Computer Behind Two Registers

The Sound/Speech Cartridge, model 26-3144, presents an even smaller host interface. `$FF7D` controls reset and always reads `$FF`. `$FF7E` accepts a command byte on write and returns status on read. The cartridge itself contains a TMS7040 microcontroller with 4 KiB of firmware, 2 KiB of static RAM, the AY-3-8913, and an SP0256-AL2 speech processor with its own 2 KiB mask ROM.

The firmware is the device's personality. It interprets individual bytes as commands, fills eight 64-byte buffers, writes AY registers, feeds allophone numbers to the speech processor, and turns English text into allophones. CoCoVM does not reproduce those rules as Rust. It executes the original cartridge firmware on an emulated TMS7040, so timing, undocumented sequences, and the command interpreter all arise from the same code as on the board.

The host must observe a handshake. Writing `$FF7E` latches the byte into TMS7040 port A, asserts INT3, and makes status bit 7 zero: busy. Reading port A clears INT3. When the firmware has consumed the byte, it raises port C bit 7; the board detects that rising edge and clears busy. A second host write while busy overwrites the first latch. The manual's warning that data is lost is therefore literal, not a queue-overflow metaphor.

The remaining status bits report two kinds of readiness. Bit 6 is the SP0256 SBY line, high when its sequencer is idle. Bit 5 is the inverted output of the Sound Activity Circuit: one means quiet and zero means PSG sound is active. Bits 4–0 read high. Busy, speech standby, and audible activity are separate facts, so software that waits for the wrong one can race ahead or wait forever.

`$FF7D` has edge-sensitive behavior. Writing bit 0 set resets the SP0256. A falling edge also resets the TMS7040 and AY and clears busy. The stored static RAM survives. CoCoVM primes the previous level high at power-on, so the first write of zero counts as a falling edge, matching the reference behavior.

The cartridge protocol exposes more than raw registers. Command `$AF` enters direct AY access, where register/value pairs continue until `$FF`. Other command ranges load sound events, AY register strings, allophone streams, or speech strings into RAM and execute one buffer or consecutive buffers. A carriage return terminates speech text; `$FF` terminates the other loaded forms. This naming lives in `ssc/commands.rs` for tests and tools, but the firmware performs the interpretation.

## Ports Become a Circuit Board

The TMS7040's four eight-bit ports are the board schematic in software. Port A reads the host latch. Port B supplies static-RAM address bits A0–A7. Port C combines RAM address and control lines: bits 0–2 provide A8–A10, while other bits double as RAM write/read control, AY bus control, the SP0256 Address Load strobe, and BUSY*. Port D is the shared data bus.

![The SSC's TMS7040 connects its four ports to the host latch, static RAM, AY-3-8913, SP0256, and BUSY handshake.](images/fig-14-02-ssc-board.svg)
*Figure 14-2. The SSC's TMS7040 connects its four ports to the host latch, static RAM, AY-3-8913, SP0256, and BUSY handshake.*

Shared pins explain why statement order matters. A port C write can store port D into RAM, select an AY address, write AY data, strobe an allophone address, and acknowledge the host. The decode uses the *new* port C value for levels and compares the old value only where an edge matters.

```rust,ignore
fn write_port_c(&mut self, val: u8) {
    let old = self.board.port_c;
    let data = self.board.port_d;
    if val & pc::RAM_CS == 0 && val & pc::RAM_RW_BDIR == 0 {
        let addr = self.board.ram_address(val);
        self.board.ram[addr] = data;
    }
    if val & pc::AY_CS == 0 {
        let bdir = val & pc::RAM_RW_BDIR != 0;
        let bc1 = val & pc::A8_BC1 != 0;
        if bdir && bc1 { self.ay.write_address(data); }
        if bdir && !bc1 { self.ay.write_data(data); }
    }
    if old & pc::ALD != 0 && val & pc::ALD == 0
        && data < ALLOPHONE_COUNT {
        self.sp0256.ald_write(data);
    }
    if old & pc::BUSY == 0 && val & pc::BUSY != 0 {
        self.board.busy = false;
    }
    self.board.port_c = val;
}
```
*Listing 14-3. A port C write decodes RAM, AY, speech, and handshake signals in board order (crates/coco-core/src/ssc/board.rs, lines 127–151).*

The AY uses BDIR and BC1 as a tiny bus protocol. Both high selects an address; BDIR high and BC1 low writes data. For a read, BDIR is low and BC1 high, and port D obtains the selected register. The same RAM R/W* line serves as BDIR, while port C bit 0 serves as both RAM A8 and BC1. Hardware economy turns two independent-looking devices into one carefully sequenced dance.

The SP0256 accepts an allophone when ALD* falls and port D is below 64, the size of the AL2 ROM's jump table. The chip's LRQ line tells the microcontroller when the one-command latch is available. On this board LRQ also reaches TMS7040 INT1. Host activity arrives on INT3. The firmware can sleep in `IDLE` and wake for either side of its job.

## Emulating the TMS7040

The `tms7000` crate models the TMS7040 as a reusable processor rather than an SSC-specific interpreter. Its address space contains a 128-byte register file at `$0000`–`$007F`, including A and B as R0 and R1; a peripheral file beginning at `$0100`; and 4 KiB of internal ROM at `$F000`–`$FFFF`. The core also provides a stack, status flags, Timer 1, ports A–D, and INT1 through INT3.

The opcode decoder expresses the regular instruction ranges as an addressing mode crossed with an operation, then handles irregular single-byte instructions separately. Twenty-nine holes execute as illegal opcodes and increment a counter instead of silently becoming useful instructions. Tests exercise arithmetic, BCD operations, branches, stack control, interrupts, peripheral registers, and memory modes in sibling test files.

Memory modes are one place where CoCoVM extends MAME on purpose. IOCNT0 selects single-chip, peripheral-expansion, or full-expansion decoding. In expansion modes, some port registers and larger address ranges route to the external bus. MAME does not implement these mode bits; the Rust core follows the cited TMS7000 manual tables. The SSC uses single-chip mode, but a reusable core should not bake that board's choice into its address decoder.

Timer 1 is another deliberate difference. CoCoVM accumulates instruction cycles and advances the timer on instruction boundaries. MAME schedules timer events and can wander by up to one cycle as other devices split a timeslice. Since MAME observes the timer only between instructions, the visible boundaries agree. CoCoVM also implements the external event-counter mode that MAME marks as a TODO.

One `TMS7040::step` performs a reset sequence, interrupt entry, or instruction and reports its cycle cost. The on-chip timer advances inside the same call. The surrounding cartridge supplies a `BoardView` implementing the processor's port bus; the CPU core does not know that port C happens to select an AY.

## Sharing Time with the MC6809E

The two processors are not run on host threads. The machine advances the cartridge by a number of CoCo E-cycles, and the cartridge converts that into a budget for the TMS7040. Both chips share a crystal relationship that makes one TMS7040 CPU cycle equal one CoCo E-cycle. The firmware executes whole instructions until the budget is no longer positive. If the last instruction overshoots, the negative balance carries into the next call.

![Each machine time slice adds CoCo E-cycles to a TMS7040 budget; complete firmware steps consume it, and any overshoot carries forward.](images/fig-14-04-tms-timeslice.svg)
*Figure 14-4. Each machine time slice adds CoCo E-cycles to a TMS7040 budget; complete firmware steps consume it, and any overshoot carries forward.*

```rust,ignore
fn run_firmware(&mut self) {
    while self.tms_budget > 0 {
        let entry = self.trace_entry();
        let step = {
            let mut view = BoardView {
                board: &mut self.board,
                ay: &mut self.ay,
                sp0256: &mut self.sp0256,
            };
            self.tms.step(&mut view)
        };
        self.tms_budget -= step.cycles as i32;
        if step.kind == StepKind::Instruction {
            self.record_trace(entry);
        }
        self.sync_interrupt_lines();
    }
}
```
*Listing 14-4. The cartridge spends an E-cycle budget on complete firmware steps and carries the overshoot (crates/coco-core/src/ssc.rs, lines 242–259).*

After the firmware runs, the cartridge advances the AY by twice the E-cycle count and the SP0256 by the original count. This order lets port strobes issued by firmware take effect before the sound chips consume the interval. It then refreshes INT1 in case the speech processor raised a new load request.

This is deterministic cooperative scheduling. A fixed sequence of MC6809E actions produces the same TMS7040 instruction boundaries, interrupt timing, sound-chip state, and trace. Threads would add synchronization and host scheduling without making the emulated processors any more concurrent. The cycle debt also prevents a short call from slicing through an instruction, something the physical CPU cannot do.

Snapshot validation checks that the restored budget lies between zero and the maximum possible one-step debt. A positive value could make firmware run before emulated time is granted; an implausibly negative value could stall it. The longest instruction is 49 cycles, and the code allows a bounded 64-cycle debt.

## Speech from a Bit Address

The SP0256-AL2 does not store sampled words. Its 2 KiB ROM contains compact programs and parameters for 64 *allophones*: sound fragments such as consonants, vowels, pauses, and transitions. The TMS7040 supplies an allophone number through the Address Load input. That number selects a two-byte jump-table slot, and the speech chip's microsequencer begins walking the ROM.

The program counter is measured in bits because operand fields are bit-packed rather than byte-aligned. Microinstructions load amplitude, pitch period, repeat count, and twelve filter coefficients; change modes; jump or call; pause; or return to the halted state. A one-deep return stack is enough for the ROM's control flow. When the previous command has been accepted, LRQ rises. SBY rises only when the sequencer has halted with nothing pending.

![The SP0256 turns an allophone address into bit-packed filter parameters, excitation, twelve lattice-filter poles, and a 10 kHz sample stream.](images/fig-14-03-sp0256-pipeline.svg)
*Figure 14-3. The SP0256 turns an allophone address into bit-packed filter parameters, excitation, twelve lattice-filter poles, and a 10 kHz sample stream.*

At the synthesis stage, a nonzero period produces voiced excitation: an impulse followed by zeros until the next pitch period. A zero period selects unvoiced excitation from a 15-bit noise shift register. The amplitude scales either source. Interpolation fields can change amplitude and period between repeats instead of making every block stationary.

The excitation enters a twelve-pole lattice filter, represented as six stages with forward and backward coefficients. Each stage combines the current sample with two delayed values, then shifts its history. Coefficient values come from the SP0250 quantization table used by the reference core. Arithmetic deliberately follows that implementation's fixed-width operations, including the final clamp and shift.

```rust,ignore
for stage in 0..STAGES {
    let [z0, z1] = self.z_data[stage];
    let acc = i32::from(samp)
        + ((i32::from(self.b_coef[stage]) * i32::from(z1)) >> 9)
        + ((i32::from(self.f_coef[stage]) * i32::from(z0)) >> 8);
    samp = acc as i16;
    self.z_data[stage] = [samp, z0];
}
Some(samp.clamp(LIMIT_MIN, LIMIT_MAX) << OUTPUT_SHIFT)
```
*Listing 14-5. Six two-delay lattice stages implement the SP0256's twelve-pole filter (crates/coco-core/src/sp0256/lpc.rs, lines 191–199).*

The speech chip has its own 3.12 MHz crystal and emits one sample every 312 clocks: exactly 10 kHz. `SP0256::step` converts CoCo E-cycles to that rate with an integer accumulator, so the sequencer and status lines advance even when no host audio device is open. `output` linearly interpolates between the two most recent 10 kHz samples at the current fractional phase. The source calls this a cheap stand-in for the board's RC low-pass filter; it is another explicit analog approximation.

The SP0256 output joins the cartridge audio after the AY. CoCoVM scales speech to 1.75/2.0 relative to the PSG, following MAME's two route gains. Unlike the AY, speech bypasses the Sound Activity Circuit, so `$FF7E` bit 5 describes PSG activity rather than every sound leaving the cartridge.

## Detecting Sound Without Understanding It

The Sound Activity Circuit answers a peculiar question: is the AY making sound? It does not inspect tone periods, mixer bits, or volume registers. It observes the cartridge's pre-mux PSG waveform and estimates its changing energy.

First, a one-pole high-pass filter removes DC. That matters because an AY channel can hold a nonzero level that should not count as continuing audible activity. The circuit takes the absolute value of the filtered signal, then feeds a leaky integrator. The integrator rises with coefficient 0.0026 and falls more slowly with 0.0003.

Two thresholds add hysteresis. An envelope above 0.05 becomes active; it must fall below 0.01 to become quiet again. Values between retain the previous state. Without that gap, status bit 5 would chatter as a decaying note crossed one threshold from sample to sample.

```rust,ignore
let y = HPF_ALPHA *
    (self.sac_hpf_prev_out + x - self.sac_hpf_prev_in);
self.sac_hpf_prev_in = x;
self.sac_hpf_prev_out = y;

let rectified = y.abs();
let coeff = if rectified > self.sac_envelope {
    ATTACK_COEFF
} else {
    DECAY_COEFF
};
self.sac_envelope += coeff * (rectified - self.sac_envelope);

if self.sac_envelope > THRESH_ON {
    self.sac_sound_active = true;
} else if self.sac_envelope < THRESH_OFF {
    self.sac_sound_active = false;
}
```
*Listing 14-6. High-pass filtering, rectification, asymmetric integration, and hysteresis produce the activity flag (crates/coco-core/src/ssc/sac.rs, lines 31–47).*

The constants come from MAME's circuit model, whose update cadence is around 44.1 kHz. CoCoVM calls it on the roughly 62.9 kHz internal audio grid introduced in Chapter 13. The source describes that rate as close enough for the same constants and notably closer than the old once-per-scanline rate. This is not a claim that the emulation derives component values from a physical schematic.

The activity detector runs whether or not the CoCo's analog mux currently selects cartridge sound. Status belongs to the cartridge, not to what the speaker happens to receive. That separation lets software prepare or monitor a sound while another source is selected.

## Verifying a Talking Cartridge

A second processor and proprietary ROM make verification tempting to reduce to “it spoke.” CoCoVM checks narrower boundaries first, then assembles them.

The `tms7000` instruction tests cover each operation family and addressing mode, interrupt entry, memory maps, ports, timer behavior, and stack rules. When the installed cartridge firmware is available, `firmware_boot.rs` runs it for 200,000 cycles. The test requires no illegal opcodes, output-configured ports C and D, a rising BUSY* write, enabled INT3, and more than twenty distinct program counters. That distinguishes a real boot from a tight trap that happens to avoid crashing.

Trace comparison supplies a second reference. The `firmware_trace` example records PC, A, B, ST, SP, and cycle count before instructions. `scripts/ssc-trace-diff.py` aligns that stream with MAME's `tracelog`. Its recorded MAME 0.289 boot comparison is identical for 32,308 instructions with two resynchronizations, up to CoCoVM's injected host byte. In that comparison, both resynchronizations are the documented one-instruction interrupt displacement caused by MAME's fractional timeslice boundaries. The script can skip up to 79 entries in either trace to find eight consecutive matches. It reports the skipped counts for the first five resynchronizations and the total number found.

Cartridge integration tests exercise host-visible behavior. Handshake tests require `$FF7D` to read `$FF`, the low five status bits and initial ready bits to be set, a `$FF7E` write to make busy immediate, and firmware execution to release it later. Another test overwrites the latch while busy and requires the newest byte to survive. Reset tests distinguish a high level from a falling edge and prove that the edge resets the AY and reboots the firmware.

The speech tests use the manual's allophone sequence for “Color Computer.” They load it into buffer 0, execute it, and require SBY to go low while speech is under way, later return high, and produce output over an audible threshold. Variants cover direct allophone input, buffer boundaries, reset, and snapshot restoration. Text-to-speech tests send ASCII followed by a carriage return and require firmware-generated speech lasting between 0.3 and 4.0 seconds. No Rust text-to-phoneme implementation is available to make that test pass accidentally.

Sound tests likewise operate through the firmware protocol. One duration comparison plays the same AY event measured in MAME 0.289 and accepts a result within 3 percent of 7.36 seconds. Separate tests cover SAC attack, decay, hysteresis, mux independence, bus routing, and the PSG cores' period, noise, envelope, register-mask, and phase behavior.

These tests establish agreement with the pinned code's cited reference and with firmware behavior when the two ROM assets are installed. They do not establish an exact analog match for the AY's shared resistor network, the GMC's physical speaker routing, the SSC activity circuit's component tolerances, or the board's RC filtering. CoCoVM states those approximations where they occur.

The chapter began with a processor that could stop while music continued. The GMC achieves that with counters and a shift register. The Sound/Speech Cartridge goes much further: one host byte interrupts a second CPU, whose firmware moves data across shared port pins to two independent sound chips. One of those chips runs a bit-addressed program that turns a pulse or noise into speech through twelve filter poles.

The common emulation technique is to keep every clocked machine honest. Counters retain phase, instructions consume cycles, overshoot becomes debt, speech samples follow a rational clock ratio, and status comes from signals rather than shortcuts. In the next part, the same discipline moves from sound to storage, where timing and signal shape decide whether a stream of pulses becomes data at all.
