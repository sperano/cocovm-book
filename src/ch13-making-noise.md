# Making Noise: The DAC, the Beeper, and the Audio Pipeline

At a BASIC prompt, `SOUND` produces a tone and `PLAY` turns a music string into notes. A sampled voice can come from a tight loop that writes changing values to `$FF20`. An Orchestra-90 cartridge can play two independent channels. These sound like three jobs for a sound chip, but the Color Computer does not have one. The first two use PIA pins, a six-bit digital-to-analog converter, a one-bit output, and an analog switch. The cartridge adds two more converters and relies on the CPU to keep time.

This sparse hardware makes audio an unusually revealing emulator problem. A register write is not merely a new value to collect at the end of a video field. Its exact cycle is part of the waveform. The host, meanwhile, asks for samples at a rate unrelated to the CoCo's clocks and keeps asking even when the desktop thread is late. A faithful route from PIA write to speaker therefore crosses three time domains: CPU cycles, a fixed internal sample grid, and the host audio device.

By the end of this chapter, you can trace the CoCo's four-way sound multiplexer, explain why a six-bit DAC can play both notes and speech, and follow a cycle-stamped write through CoCoVM's grid, filters, resampler, bounded queue, and device callback. You can also see where the model deliberately smooths analog switching and host scheduling without hiding the underlying timing.

## A Sound System Made from Spare Pins

[Chapter 9, *The PIAs*](ch09-the-pias.md) introduced PIA1 port A as several pieces of hardware sharing one byte. Bits PA2 through PA7 drive a six-bit DAC. A value written to `$FF20` reaches those pins only where DDRA marks them as outputs; the DAC level is the pin value shifted down by two. PA0 and PA1 retain their cassette-input and serial-output jobs.

The DAC does not connect straight to the speaker. It is one input of an MC14529 analog multiplexer. PIA0 CA2 and CB2 choose the input, while PIA1 CB2 supplies SNDEN, the enable signal. The four selections in CoCoVM's model are:

| PIA0 CB2 (SEL2) | PIA0 CA2 (SEL1) | Selected source |
| ---: | ---: | --- |
| 0 | 0 | Six-bit DAC |
| 0 | 1 | Cassette input |
| 1 | 0 | Cartridge sound input |
| 1 | 1 | Ground |

The cassette source has another gate. PIA1 CA2 controls the cassette motor relay, and CoCoVM admits cassette input to the mux only while the tape is playing and the relay is active. This separates selecting the cassette from turning its transport on.

PIA1 PB1 takes a shorter path. It is a single-bit sound output, usually called the beeper here, and joins the final mono mix without passing through SNDEN or the MC14529 selection. Software can therefore make a square wave by alternating one bit even while the DAC path is inhibited. Both internal sources are centered in CoCoVM's stereo stream.

![The DAC, cassette, and cartridge feed an enabled four-way mux, while the beeper bypasses it on the way to the speaker.](images/fig-13-01-sound-circuit.svg)
*Figure 13-1. The DAC, cassette, and cartridge feed an enabled four-way mux, while the beeper bypasses it on the way to the speaker.*

This circuit rewards careful language. SNDEN does not mean “all sound enabled.” It controls the mux. PB1 remains connected, and a cartridge with its own output path may remain audible. Nor does selecting `%11` erase a stored DAC value. The PIA latch and the converter still hold it; the mux merely selects ground instead.

The model derives its inputs from actual PIA pins, not only output latches. That preserves the MC6821's direction rules. A bit left as an input cannot drive the DAC or beeper merely because software wrote a one into its hidden latch. The snapshot also reads both C2 outputs and the cartridge's current stereo latches:

```rust,ignore
fn snapshot_audio_inputs(&self) -> crate::audio::AudioInputs {
    const SINGLE_BIT: u8 = 0x02;
    let (cart_left, cart_right) = self.cart.sound_levels();
    crate::audio::AudioInputs {
        dac: (self.pia1.a.output & self.pia1.a.ddr & 0xFC) >> 2,
        single_bit: self.pia1.b.output & self.pia1.b.ddr & SINGLE_BIT != 0,
        snden: self.pia1.b.c2_output(),
        sel: u8::from(self.pia0.b.c2_output()) << 1 | u8::from(self.pia0.a.c2_output()),
        cassette_relay: self.pia1.a.c2_output(),
        cart_left,
        cart_right,
    }
}
```
*Listing 13-1. The audio snapshot observes PIA pin directions, mux controls, and cartridge latches (crates/coco-core/src/bus/audio_bridge.rs, lines 13–26).*

The gain constants in `audio.rs` are part of the emulator's mix, not measurements of voltages at a particular physical speaker. Full-scale DAC and cartridge paths use 0.75, the beeper 0.25, and cassette playback 0.35. Those choices keep the paths in useful proportion and leave headroom for sources that add together. CoCoVM's comments tie the mux routing and transition behavior to MAME's `coco.cpp`; they do not claim that these normalized gains reproduce every analog component tolerance.

## Notes, Music, and Sample Loops

BASIC's `SOUND` and `PLAY` commands expose this sparse circuit as notes and music. That software-facing abstraction does not add a timer or oscillator to the hardware: producing the waveform still requires timed software activity through the PIA. The abstraction is musical; the hardware remains a DAC and control lines.

That distinction explains why sound consumes processor time. There is no frequency register to program and leave running, no envelope unit, and no “note finished” interrupt. The CPU must create the transitions. A program doing other work either interleaves it with the waveform or accepts that the timing changes.

Digitized playback uses the same mechanism at a finer scale. A loop loads a sample level, writes it to `$FF20`, waits or spends a known number of instruction cycles, and repeats. Six bits provide 64 possible levels. The upper six bits of the byte carry them, so consecutive DAC steps in a byte stream differ by four. The performance fixture uses exactly that shape: it configures PA2–PA7 as outputs, selects the data register, chooses mux input `%00`, raises SNDEN, and runs a `STA`/`ADDA #4`/branch loop.

The waveform is therefore encoded in two things: the values and the intervals between writes. Move a write by several CPU cycles and you move an edge. Sample only once at the end of a scanline and a pulse that rises and falls within that line disappears completely. That was the aliasing defect that led to CoCoVM's present audio grid.

The PIA's shared duties can also disturb careless playback. CA2 and CB2 select joystick inputs as well as sound-mux inputs. Joystick polling may switch the mux while a sound is under way. SNDEN lets software inhibit the switch. CoCoVM follows MAME's model by holding the prior output while inhibited; turning “disabled” into zero instead would create a click.

## Holding and Crossing Between Sources

`AudioMux` is stateful because a multiplexer transition cannot be represented faithfully as a stateless table lookup. It remembers the current output, the selected target, the level at which a transition began, and its progress through a fade.

When SNDEN is low, `mux_source` returns `Inhibited`. `AudioMux::sample` then returns the previous output unchanged. A DAC write can occur during that interval without moving the speaker level. When software raises SNDEN again, the newly selected source may differ from the held output. CoCoVM crosses from one to the other over 0.5 ms, following the ramp used by MAME's CoCo sound model.

```rust,ignore
if target != self.target {
    self.target = target;
    self.fade_from = self.output;
    self.fade_sample = 0;
}
if target == MuxSource::Inhibited {
    return self.output;
}

let fade_samples = (MUX_CROSSFADE_SECONDS * sample_rate).max(1.0) as u32;
if self.fade_sample < fade_samples {
    let fraction = self.fade_sample as f32 / fade_samples as f32;
    self.output = self.fade_from + (target_level - self.fade_from) * fraction;
    self.fade_sample += 1;
} else {
    self.output = target_level;
}
```
*Listing 13-2. Inhibition holds the mux output, while a source change starts a 0.5 ms linear crossfade (crates/coco-core/src/audio.rs, lines 99–115).*

The first sample after constructing a live machine starts from an initialized, inhibited mux. Restored older snapshots use the type's default path, which adopts the first source immediately; the comment records this compatibility choice. The transition state itself is serialized, so a current snapshot can resume partway through a fade rather than introducing a new edge.

After the mux, `mix_direct` adds always-connected sources. The beeper adds the same amount to left and right. Cartridge latch outputs and crystal-clocked cartridge generators add independently to each channel. This ordering matters for the Orchestra-90: its two latches do not pass through the CoCo's mono mux and must not become silent merely because SNDEN is low.

## Four Samples Across Every Scanline

[Chapter 8, *Keeping Time*](ch08-keeping-time.md) showed that CoCoVM finishes each scanline at a definite CPU cycle. Audio uses that boundary as a convenient grid, but no longer as its only observation point. Every write that may alter a latched sound input calls `note_audio_write`. The bus takes a fresh `AudioInputs` snapshot, compares it with the previous snapshot, and records an `AudioEvent` only if something changed. Each event carries the completed write's `cycle_clock` value and the state from that cycle onward.

At the right edge of the line, `flush_line_audio` divides the actual cycle span into four slots. Four times the NTSC line rate is about 62.9 kHz. The exact rate follows the configured number of lines per field and field rate, so PAL and NTSC do not share a magic sample-rate literal.

![Cycle-stamped writes divide a scanline into held intervals that are replayed at four grid-slot boundaries.](images/fig-13-02-event-grid.svg)
*Figure 13-2. Cycle-stamped writes divide a scanline into held intervals that are replayed at four grid-slot boundaries.*

For each slot, the machine advances through every event whose timestamp is at or before the slot boundary. The most recent snapshot becomes the slot's latched state. A write after the final boundary still matters: it becomes `audio_line_inputs` for the next line even though no slot in the current line sampled it.

```rust,ignore
let span = line_end.saturating_sub(line_start).max(1);
let sample_rate = self.audio_sample_rate();
let slot_dt = 1.0 / sample_rate;
let cassette_bit = self.bus.cassette.playing() && self.bus.cassette.input_bit();

let events = &self.bus.audio_events;
let mut inputs = self.audio_line_inputs;
let mut cursor = 0;
for k in 0..u64::from(audio::OVERSAMPLE) {
    let slot_start = line_start + span * k / u64::from(audio::OVERSAMPLE);
    while cursor < events.len() && events[cursor].cycle <= slot_start {
        inputs = events[cursor].inputs;
        cursor += 1;
    }
    let ay = self.bus.cart.audio_sample();
    let generators = self.bus.cart.generator_sample(slot_dt);
    let mux = self
        .audio_mux
        .sample(&inputs, cassette_bit, ay, sample_rate);
    self.audio_buffer
        .push(audio::mix_direct(mux, &inputs, generators));
}
// Final-slot-tail events carry over as next line's start state.
self.audio_line_inputs = self.bus.audio_inputs;
self.bus.audio_events.clear();
```
*Listing 13-3. Each slot replays preceding events, samples generator sources, and appends one stereo frame (crates/coco-core/src/machine/audio.rs, lines 33–57).*

The actual line span matters because CPU scheduling can leave neighboring lines with different cycle counts. Integer division places each slot relative to that span instead of assuming every line is identical. This is *grid quantization*: an edge lands on the first grid boundary at or after its timestamp rather than at an arbitrary host sample. Four slots cannot reproduce every CPU-cycle edge, but they retain sub-scanline structure at a manageable fixed rate.

The old path took one point per line, about 15.7 kHz on NTSC. Besides the low rate, point sampling could miss energy. Suppose the DAC rises ten cycles into a line and falls thirty cycles later. The final state is the original low level. An end-of-line sampler reports silence, whereas the four-slot replay includes the high interval. `tests/audio_grid.rs` constructs precisely this pulse and requires at least one loud grid slot followed by a silent last slot.

Not every source is a latch. Cartridge chips with their own clocks must advance through time even when no CPU write occurs. `flush_line_audio` samples the mux-gated cartridge source and calls `generator_sample(slot_dt)` once per slot. Cassette input is slower—its 1,200/2,400 Hz square wave is sampled once per line—while the selected result still passes through the stateful mux at every slot. This split prevents a cycle-event list from pretending that an autonomous oscillator changes only when the CPU touches it.

The machine accumulates stereo frames until the frontend drains them. One NTSC field contributes 262 lines times four slots, or 1,048 frames. `audio_sample_rate` reports the matching configured rate, keeping the data and its clock together.

## Crossing into Host Time

The desktop application services a VM in field-sized work, then drains `Machine::take_audio` and passes the frames with their source rate to `AudioOutput`. Fast-forward is an exception: unthrottled emulation generates audio much faster than a device can play it, so the application drains and discards those frames. The device queue then fades toward silence like any other production gap.

Normal playback passes through a producer pipeline before it reaches the audio callback:

![Core stereo frames pass through DC blocking, optional anti-alias filtering, gain, resampling, a bounded ring, and the cpal device callback.](images/fig-13-03-host-pipeline.svg)
*Figure 13-3. Core stereo frames pass through DC blocking, optional anti-alias filtering, gain, resampling, a bounded ring, and the cpal device callback.*

First, a one-pole DC blocker removes steady offset. The six-bit DAC produces unipolar levels and can park above zero; sending that value unchanged would center the host waveform incorrectly and could leave a click when playback stops. The filter uses `y[n] = x[n] - x[n-1] + 0.995y[n-1]`, which rejects a constant level while retaining changing audio.

Next comes gain. CoCoVM applies a fixed master gain of 0.6 and the user's volume setting, whose default is 0.5. Muting happens later, after the filters and resampler continue to advance. Keeping their state current prevents unmuting from resuming stale history.

The internal rate commonly exceeds a host device's 44.1 or 48 kHz rate. Decimation without a filter would fold content above the device's Nyquist frequency back into the audible band. When the source rate is higher than the device rate, CoCoVM therefore applies a two-pole Butterworth low-pass at 0.45 times the device rate. Upsampling does not need this anti-alias stage.

A streaming linear resampler then changes rates. Its step is `source_rate / device_rate`; an output frame interpolates between adjacent input frames, and a fractional position decides where the next one falls. The resampler carries both that position and the last input frame across batches. Without those two pieces of state, every UI update would introduce a phase discontinuity at its boundary.

```rust,ignore
let n = input.len();
if n == 0 {
    return;
}
loop {
    let i = self.pos.floor() as usize;
    if i >= n {
        break;
    }
    let frac = (self.pos - i as f64) as f32;
    let a = if i == 0 { self.prev } else { input[i - 1] };
    let b = input[i];
    out.push([a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac]);
    self.pos += step;
}
self.prev = input[n - 1];
self.pos -= n as f64;
```
*Listing 13-4. The resampler carries a fractional position and the prior frame across producer batches (crates/coco-egui/src/audio.rs, lines 141–158).*

The processed device-rate frames enter a `Mutex<VecDeque<[f32; 2]>>`. Its logical capacity is 250 ms at the device rate. If a producer batch would exceed that limit, `enqueue` drops the oldest queued frames before appending the newest ones. The choice bounds latency and memory: after the UI falls behind, the speaker catches up to current emulated time instead of playing an ever-growing backlog.

The mutex is the only synchronization between the UI producer and cpal's device thread. The callback locks it, removes one stereo frame for each requested host frame, and maps channels. A mono device receives the average of left and right. With two or more channels, even channels receive left and odd channels receive right.

Opening audio is allowed to fail. No default device, unsupported configuration, or stream error leaves `AudioOutput` disabled, logs a warning, and turns producer calls into no-ops. The VM continues to run. Reset, power cycle, and state restoration clear queued audio and all filter and resampler history so samples from the old machine state cannot bleed into the new one.

## When the Device Finds an Empty Queue

The host device owns the deadline. Once its stream starts, the callback must fill each buffer whether or not the UI thread has produced enough frames. Returning an abrupt zero at the first empty read would turn an ordinary scheduling delay into a sharp discontinuity.

CoCoVM instead holds the most recently delivered stereo frame and multiplies both channels by a fixed decay for every missing frame. The decay is chosen so the held level reaches 0.001 of its original amplitude, −60 dB, after 50 ms. A newly available frame replaces the held value immediately.

```rust,ignore
for frame in data.chunks_mut(self.channels) {
    if let Some(sample) = buf.pop_front() {
        self.held = sample;
    } else {
        #[cfg(feature = "perf")]
        {
            missing += 1;
        }
        self.held[0] *= self.decay;
        self.held[1] *= self.decay;
    }
    self.write_frame(frame);
}
```
*Listing 13-5. An underrun decays the held frame instead of jumping directly to zero (crates/coco-egui/src/audio/stream.rs, lines 66–78, instrumentation omitted).*

This is damage control, not a substitute for continuous production. The September 2026 audio measurements show why the distinction matters. Reusing core and producer buffers removed their warmed-up allocation traffic and raised measured headless DAC and cartridge throughput. The native runs retained about 60 fields per second per VM and observed no queue overflow. They still recorded missing frames in foreground playback, and the report explicitly says that its short captures do not establish glitch-free audio.

The same measurements support keeping the mutex rather than replacing it on instinct. Observed callback lock waits and holds were small compared with the roughly 11.6 ms callback period, and isolated callback workloads allocated no memory. That evidence is specific to the measured Apple M3 Max and device configuration. It shows that the chosen synchronization was not the dominant measured problem; it does not prove that every host will avoid underruns.

## Two More DACs in a Cartridge

The Orchestra-90/CC adds an 8 KiB program ROM and two eight-bit R-2R DACs. `$FF7A` latches the left channel and `$FF7B` latches the right. Both registers are write-only: reads float as open bus. There is no cartridge timer or interrupt to pace samples, so its software uses CPU delay loops just as the internal DAC path does.

```rust,ignore
fn write(&mut self, addr: u16, val: u8) {
    match addr {
        LEFT_DAC_REG => self.left = val,
        RIGHT_DAC_REG => self.right = val,
        _ => {}
    }
}

// ...

fn sound_levels(&self) -> (f32, f32) {
    const DAC_MAX: f32 = u8::MAX as f32;
    (
        f32::from(self.left) / DAC_MAX,
        f32::from(self.right) / DAC_MAX,
    )
}
```
*Listing 13-6. The Orchestra-90's two write-only latches become independent normalized channels (crates/coco-core/src/orch90.rs, lines 80–86 and 96–104).*

The latches hold between writes and hard-pan: a full left latch with a zero right latch produces left-only output. They are always connected to their cartridge output, independent of SNDEN and the internal mux. In a Multi-Pak Interface, analog sound is common to all slots, so a held Orchestra-90 level remains on the wire even when another slot is selected. Its fully decoded `$FF7A` and `$FF7B` writes also reach the cartridge regardless of the MPI switch position.

CoCoVM's model follows MAME's Orchestra-90 device and the hardware reference named in its source comment. It also ties CART* to Q for autostart, reusing the ordinary ROM Pak mechanism. The test suite can therefore check more than two struct fields: a synthetic cartridge program boots at `$C000`, writes marker values into both latches, and produces audible machine samples.

TODO(screenshot): Capture a running CoCoVM machine with an Orchestra-90 inserted and the **Orchestra-90** level-meter window open, showing different nonzero values in the left and right bars; crop to the VM and meter windows as Figure 13-4.

The meter reads the raw latch bytes, not filtered host output. That is useful when debugging cartridge software: a stationary bar means the CPU stopped changing the corresponding DAC even if the audio pipeline is still fading or playing queued frames.

## Tests That Listen Without Speakers

Audio verification should not depend on a person's ears, a particular output device, or real-time host scheduling. CoCoVM tests the boundaries separately.

`tests/sound.rs` configures PIA directions and control lines through the bus. It proves that the internal DAC reaches the mono mix only with SNDEN high and mux selection `%00`, and that PB1 remains audible with SNDEN low. It also checks that every scanline contributes exactly four grid frames.

`tests/audio_grid.rs` advances a parked machine by deterministic instructions, writes audio registers at selected points within a line, and inspects only that line's four frames. One test requires a mid-line write to divide quiet and loud slots. The regression test raises and lowers the DAC within one line, proving that the pulse the old point sampler lost now survives. Further tests cover centered beeper output, inhibited hold, and a crossfade whose steps remain bounded before it settles.

`tests/orch90.rs` checks exact register decode, open-bus reads, independent latches, hard-panned stereo, mux independence, MPI behavior, autostart, and an audible machine stream. Frontend unit tests exercise DC rejection, low-pass attenuation, resampler state across batches, queue bounds, mute and reset behavior, channel mapping, and the 50 ms underrun fade with a headless `AudioOutput`.

The performance fixture has its own important test: it verifies that the synthetic DAC program configured the PIA and branch correctly before anyone treats its throughput as evidence. Earlier fixture code wrote `$FF20` while the DDR was still selected, left SNDEN low, and branched to the wrong place. It was fast, silent, and useless. The corrected tests check loop progress, changing finite samples, mono routing, expected sample counts, and changing video frames. None asserts an absolute wall-clock speed.

Together these tests establish the digital model at the pinned commit. They do not verify the chosen normalized gains against a physical CoCo's speaker voltage, nor do the retained performance captures prove uninterrupted playback on every host. Those limits stay visible because audio can sound plausible while being wrong in timing, routing, or evidence.

The CoCo's ordinary sound hardware is a lesson in making timing do the work that dedicated silicon does elsewhere. A six-bit latch becomes notes or speech because the CPU changes it at meaningful instants. CoCoVM preserves those instants first as events, then as a denser grid, and only afterward adapts them to host time. The next chapter keeps the same pipeline but attaches devices that generate sound on their own: programmable tone and speech chips whose clocks continue after the CPU stops writing.
