# Cassettes

Type `CLOAD` at a Color BASIC prompt and the machine appears to wait for a sound. A relay clicks in a real CoCo, the cassette motor starts, and a stream of two tones becomes a program. Type `CSAVE"X"` and the path reverses: software turns numbers into a waveform, the recorder commits it to magnetic tape, and a later `CLOAD"X"` reconstructs the bytes.

There is almost no dedicated digital hardware in that path. A motor relay, the six-bit sound DAC, and one PIA input pin connect the computer to an ordinary cassette recorder. The ROM supplies the modem in software. This makes cassette I/O a compact study in emulation: bytes become bits, bits become time, analog crossings become logic levels, and a mechanical delay can decide whether a load succeeds.

How long should a one last? You can measure it in CPU cycles as the ROM writes a tape. Then you can use that measurement to play a `.cas` file back through the same PIA and see whether the ROM recognizes its own work.

## Three Wires and a Recorder

[Chapter 9, *The PIAs: Keyboard, Joysticks, and the Lines Between*](ch09-the-pias.md) introduced the pins shared by cassette I/O. PIA1 CA2 drives the motor relay. PIA1 PA2 through PA7 feed the six-bit DAC used for sound and cassette output. PIA1 PA0 receives the cassette input after the machine's analog circuitry has reduced the waveform to a logic level. Software reaches port A through `$FF20` and its control register through `$FF21`.

The direction registers still apply. The DAC sees the actual output pins, so a one in the port latch contributes only when the corresponding DDRA bit is an output. On input, CoCoVM drives PA0 from the deck and lets the other unused input pins float high. The same port byte can therefore contain cassette input, serial output, and DAC output without those jobs becoming interchangeable.

![PIA1 connects the CPU to the cassette motor relay, the six-bit record DAC, and the playback comparator.](images/fig-15-01-cassette-block.svg)
*Figure 15-1. PIA1 connects the CPU to the cassette motor relay, the six-bit record DAC, and the playback comparator.*

The relay is a control signal, not a request to load a file. With CA2 low, the tape head does not move and the input idles high. Raising CA2 starts the transport; lowering it freezes the position. `CLOAD` and `CSAVE` may stop and restart the motor during one command, so the emulator cannot treat the first falling edge as end of tape.

The record path also shares the DAC with sound and joystick comparison. CoCoVM observes a cassette output after a PIA1 port-A data or direction write, the same events at which the pin level can change. A write to the control register can change the motor relay but does not invent a DAC transition. This distinction matters because the recording is made from edges and their times, not from every bus write.

## Bytes on Tape

A `.cas` file is not sampled audio. It stores the decoded byte stream that the ROM reads and writes. Runs of `$55` establish bit timing and byte alignment. A `$3C` sync byte announces a block, followed by a type byte, a length byte, the payload, an eight-bit checksum, and a trailing `$55`.

The checksum is the low eight bits of the sum of the type, length, and payload bytes. The block types exercised by the pinned test suite are `$00` for the 15-byte namefile block, `$01` for data, and `$FF` for end of file. A BASIC program normally appears as a namefile, one or more data blocks, and an end block, with leader bytes before the points where the ROM must regain synchronization.

| Part | Purpose |
| --- | --- |
| `$55` leader run | Establish the repeating bit pattern and byte phase |
| `$3C` | Mark the start of a block |
| Type, length | Identify the block and size its payload |
| Payload | Carry the namefile fields or program data |
| Checksum | Sum type, length, and payload modulo 256 |
| `$55` trailer | End the block and provide the start of another leader |

Bytes go onto the wire least-significant bit first. A zero is about 1,100 Hz and a one about 2,060 Hz in the stock ROM's measured output. Each bit occupies one complete tone cycle, so a one consumes about half the time of a zero. The familiar nominal description of 1,200 and 2,400 Hz is useful shorthand; CoCoVM uses the measured periods because the ROM's own loops are what the virtual machine must satisfy.

The format has two kinds of synchronization. The alternating bits of `$55` help the receiver find the tone and byte phase. The `$3C` value then identifies a block boundary. During recording, CoCoVM slides a bit window until it sees leaders and sync; only then does it read byte-aligned fields. Once the length byte arrives, the decoder knows how many bytes complete that block before it returns to the hunt.

```rust,ignore
if window == LEADER {
    leader_count += 1;
    window_bits = 0;
} else if window == SYNC {
    out.extend(std::iter::repeat_n(LEADER, leader_count));
    out.push(SYNC);
    leader_count = 0;
    window_bits = 0;
    state = BlockState::Locked {
        seen: 0,
        total: usize::MAX,
    };
}
```
*Listing 15-1. The recording decoder hunts bit by bit for leader and sync before locking to byte boundaries (`crates/coco-core/src/cassette/demodulate.rs`, lines 107–119).*

The decoder preserves framing bytes, but it does not validate the checksum. The ROM does that while loading, and the integration tests independently parse recorded blocks and assert their checksums. Keeping those responsibilities separate lets the deck reproduce a damaged tape rather than quietly repairing it.

## The Tones the ROM Actually Makes

The waveform is not divided into perfectly equal high and low halves. The calibration example boots the pinned CoCo 3 ROM, types a short BASIC program and `CSAVE"X"`, then records every DAC transition with its CPU-cycle timestamp. Its midpoint-crossing histogram shows four modal half-cycle lengths:

| Bit | High half | Low half | Full period | Approximate frequency |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 396 cycles | 418 cycles | 814 cycles | 1,100 Hz |
| 1 | 207 cycles | 227 cycles | 434 cycles | 2,060 Hz |

The low half is 22 cycles longer for either bit. That small asymmetry is operational rather than decorative. The ROM classifies an incoming bit with polling-loop counts. A symmetric zero tone puts its half-cycle close to the decision boundary; reproducing the measured widths keeps the count on the side the ROM expects.

![A zero bit uses 396 high and 418 low CPU cycles; a one uses 207 high and 227 low cycles.](images/fig-15-02-bit-tones.svg)
*Figure 15-2. A zero bit uses 396 high and 418 low CPU cycles; a one uses 207 high and 227 low cycles.*

CoCoVM stores the full periods as 814 and 434 cycles for classification. Their midpoint, 624 cycles, is the recording threshold: a measured period at or below it is a one, and a longer one is a zero. A period longer than twice the zero period is treated as a discontinuity. The decoder then abandons byte lock and hunts for a leader again, which is what an inter-block gap or transport disturbance requires.

The virtual playback signal is squared because PA0 sees the result of the cassette input circuitry rather than an audio sample. Each bit cell begins low. After 396 or 207 cycles it becomes high, then returns low at the next cell. This is the SALT-inverted rendering verified by the ROM's ability to lock, and it is distinct from the upright sine that CoCoVM writes to a WAV file for external audio tools.

## Playing a Decoded Tape

The deck tracks a byte position, a bit number from zero through seven, and the cycles elapsed inside the current bit. `tick` receives the cycles consumed by each CPU unit. It advances only while CA2 says the motor is on. Once enough cycles complete the current tone, it moves to the next bit and eventually the next byte.

Starting a motor is not the same as moving tape at speed. On every off-to-on transition, CoCoVM arms a delay of `65,536 × 8`, or 524,288 CPU cycles—about 0.59 seconds at 894,886 Hz. During that interval the position remains fixed and PA0 idles high.

That delay mirrors a dependency in the ROM, not an attempt to simulate belts and flywheels. The ROM executes a blind delay of roughly half a second whenever it starts the motor. Without a matching virtual spin-up, the file begins moving during a period when the ROM is not listening. `CLOAD` stops and starts between the namefile and data blocks; on the second start, its lock-on routine can otherwise consume the 128-byte leader before it begins decoding useful data.

```rust,ignore
if motor_on && !self.motor_was_on {
    self.spinup_left = MOTOR_SPINUP_CYCLES;
}
self.motor_was_on = motor_on;
if !motor_on {
    // ...
    return;
}
if self.spinup_left > 0 {
    self.spinup_left = self.spinup_left.saturating_sub(cycles);
    return;
}
self.clock += u64::from(cycles);
```
*Listing 15-2. An off-to-on relay edge arms spin-up, during which the tape clock and position remain still (`crates/coco-core/src/cassette.rs`, lines 295–314, recording-idle branch trimmed).*

At end of tape, or while the motor is off or spinning up, `input_bit` returns high. Otherwise it selects the measured high-half width for the current bit and compares it with the elapsed cycles. The PIA read path puts that result on PA0 while every other unused port-A input remains high.

This representation also makes seeking uncomplicated. The frontend seeks in decoded bytes, not audio samples. Rewind sets the position to zero, the first bit, and zero elapsed cycles. Seeking beyond the file clamps to its length. A pending recording is finalized first so moving the head cannot silently discard captured output.

## Recording Edges, Then Finding Bytes

Playback begins with bytes and generates time. Recording begins with time and must recover bytes. Whenever the PIA1 DAC level changes while the motor runs, `record_dac` appends the new six-bit level and the motor-on cycle clock. Repeated writes of the same level add nothing. Motor-off time does not advance that clock, so the ordinary pause between blocks does not masquerade as an enormous tone period.

Demodulation first finds crossings around half the maximum captured level. Successive rising crossings delimit a full tone period. The 624-cycle threshold turns each period into a zero or one, and a long break inserts a discontinuity. A final falling crossing can salvage the last bit from its half-width, preventing the last byte from being stranded only because the capture ended before another rise.

The next stage hunts at bit granularity for `$55` and `$3C`, as Listing 15-1 shows. After sync it assembles LSB-first bytes until type, length, payload, checksum, and trailer are complete. A break drops the lock and clears the partial window. This hunt-and-lock design tolerates starting a capture in the middle of noise or returning from a motor gap without assuming the next bit is a byte boundary.

![Recording moves from DAC edges through period classification and leader hunting to a block-aligned byte stream, then splices it at the head.](images/fig-15-03-recording-state-machine.svg)
*Figure 15-3. Recording moves from DAC edges through period classification and leader hunting to a block-aligned byte stream, then splices it at the head.*

CoCoVM writes the decoded bytes only if you have mounted a tape and the stream contains `$3C`. This guard discards stray DAC activity without changing the tape. A valid recording truncates the old byte stream at the head position captured on its first transition and appends the decoded bytes. Recording after loading one file therefore places a second file after it; recording from a rewound head overwrites from the beginning. The operation is a splice at the head, but it does not preserve an old tail beyond that point.

The virtual deck cannot know immediately whether a stopped motor marks a short inter-block pause or the end of `CSAVE`. It waits for two seconds of motor-off emulated time before automatically finalizing. The ROM's ordinary gap is about half a second, so the capture survives it. Rewind and explicit seek finalize immediately. Once a valid recording lands, the frontend receives a one-shot notification and writes the dirty tape back rather than waiting for eject or shutdown.

The position counter shown by the frontend also works during recording. Counting rising midpoint crossings gives approximately one bit per tone cycle, so eight crossings advance the live byte estimate. A partial burst can put the estimate one bit ahead, and re-hunting after a gap costs a few bits; final demodulation remains authoritative.

## Audio Files at the Boundary

Decoded `.cas` files are compact and exact for emulation, but real tape decks and many audio tools expect a waveform. `synthesize_wav` converts each byte LSB first into one sine cycle per bit using the measured full periods. It writes mono, unsigned eight-bit PCM at 44.1 kHz, with one second of midpoint silence before the data and 0.25 seconds after it. Those silences give a physical transport and automatic gain control time to settle; they are export conventions, not CoCo timing facts.

Import accepts PCM WAV files with eight- or 16-bit samples, any nonzero channel count, and any declared sample rate. It uses the first channel. The decoder finds the minimum and maximum sample, centers a hysteresis band on their midpoint, and changes logical state only after the signal crosses beyond that band. The deadband is five percent of the peak-to-peak range on either side of the midpoint. It suppresses small noisy movements that would otherwise appear as extra edges.

Cable wiring and recording equipment can invert a waveform. CoCoVM therefore decodes both polarities. It prefers the candidate containing `$3C`, since block sync is stronger evidence than raw output length, and otherwise keeps the longer decode.

```rust,ignore
let normal = capture_transitions(&samples, mid, hysteresis, false, cpu_hz, fmt.sample_rate_hz);
let inverted = capture_transitions(&samples, mid, hysteresis, true, cpu_hz, fmt.sample_rate_hz);

Ok(choose_best_decode(
    demodulate(&normal),
    demodulate(&inverted),
))
```
*Listing 15-3. WAV import converts both polarities to transitions and chooses between their decoded byte streams (`crates/coco-core/src/cassette_wav.rs`, lines 394–400).*

The WAV parser walks RIFF chunks rather than assuming `fmt ` comes first, rejects non-PCM formats and unsupported sample depths, and reports truncated chunks as errors. The test suite also widens exported eight-bit samples to signed 16-bit PCM and verifies that import recovers the same tape.

TODO(screenshot): Capture a running CoCoVM VM during `CLOAD` with a tape mounted, the cassette icon red and its reels turning, and the status-bar `filename.cas [position/length]` counter visible; crop to the VM window as Figure 15-4.

*Figure 15-4. The cassette counter advances as BASIC loads the program.*

The status icon is intentionally a status display rather than a transport model. It turns red while the relay is closed. Its reels turn with byte progress, continue at a fixed visual speed during spin-up or a parked motor, and stop when the motor does. The label reports the mounted file and decoded-byte position.

## Verification from Pins to BASIC

The fastest tests avoid ROMs. One plays a framed byte stream through the virtual deck, samples the squared PA0 output in seven-cycle steps, converts the inverted signal back to transitions, and requires demodulation to reproduce every input byte. Seven divides neither bit period, so successive samples land at different offsets from the edges. Other tests prove that motor-off freezes position and captures nothing, that seeking clamps, and that sync-less activity is discarded.

Recording tests exercise the state machine rather than only its helper functions. They check the live counter, appending a second file at the current head, overwriting from a rewind, preserving a capture through a short motor gap, finalizing it after two seconds, and reporting a landed recording exactly once. WAV tests cover exact byte round trips, inverted polarity, 16-bit import, malformed headers, and non-PCM rejection.

The CoCo 3 integration test boots the ROM, types `10 PRINT "HI"`, performs `CSAVE"X"`, checks the decoded namefile, data, end block, and every checksum, rewinds, clears the program, performs `CLOAD`, and runs it. The screen must print `HI`. A sibling CoCo 2 boot test repeats the round trip through the plain SAM bus path. Both require the ROM assets; when they are absent, they return without claiming that the ROM path ran.

The calibration example supplies different evidence. It records the stock ROM's transitions and prints histograms of edge and midpoint-crossing intervals. Those measurements support the half-cycle constants and LSB-first framing used by the implementation. They do not establish how every recorder, tape formulation, or aging CoCo analog stage behaves. WAV hysteresis remains a tunable heuristic, and checksum acceptance remains the ROM's responsibility.

When you type `CLOAD`, the ROM has to wait for the motor, find the leader, and time the transitions on PA0 before it can read a single program byte. CoCoVM keeps those layers visible: `.cas` holds the bytes, the deck turns them into measured tones, the relay gates time, and recording reconstructs alignment from edges. [Chapter 16, *Floppy Disks: The WD1773 and the FD-502*](ch16-floppy-disks.md) replaces the tape's serial patience with a floppy controller that can halt the processor when a byte is due.
