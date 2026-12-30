# Printers, Serial Ports, and the Clock

Type `LLIST` at a BASIC prompt and the screen barely changes. Somewhere beyond the computer, however, a print head is expected to hammer a row of pins against an inked ribbon. The CoCo has no UART dedicated to that printer. Its ROM makes a serial transmitter from a PIA output, one carefully timed bit at a time.

Follow one byte from `LLIST` to the paper and you have to decide which clock to trust. The printer decoder measures CPU cycles. A 6551 ACIA in a cartridge has its own crystal. And if you stop the debugger for a minute, the battery-backed clock should still be a minute ahead when you resume.

## Ten Bit Cells on a PIA Pin

The built-in serial path is a *bit-banger*: software changes PIA1 port A bit 1, the signal that appears at `$FF20`, rather than loading a byte into a UART. The line rests high, or *mark*. A falling edge begins a frame with one low start bit. Eight data bits follow least significant bit first, then one high stop bit. There is no parity. PIA1 port B bit 0 is the printer's BUSY input.

![A printer byte begins with a falling start bit, carries eight least-significant-bit-first data cells, and ends with a high stop bit.](images/fig-19-01-bit-banged-byte.svg)
*Figure 19-1. A printer byte begins with a falling start bit, carries eight least-significant-bit-first data cells, and ends with a high stop bit.*

Color BASIC times each bit with a delay loop. The count `N` in `LPTBTD` gives a period of `78 + 16 × N` CPU cycles. The default, `N = 88`, gives 1,486 cycles per bit, close to 600 bits per second at the normal 894,886 Hz clock. The `$FFD9` speed poke halves the time those cycles take, so the same loop sends about 1,200 bits per second. A `POKE 150,n` changes the sender's loop count. If you change the bit period that way, you also need to set the receiver's sampling period with `BitBanger::set_bit_period`.

```rust,ignore
/// Default bit period in CPU cycles. The ROM uses `cycles_per_bit = 78 + 16*N`
/// with
/// ROM's live `LPTBTD` default N = 88 (`$0058` at ROM init table `$A10D`,
/// file offset `0x210D`), giving 600 baud at the normal 0.894886 MHz CoCo 3
/// clock (wiki `cocovm/bitbanger-spec` "Baud timing"). A settable field on
/// [`BitBanger`] so `POKE 150,n` (a new N) or the `$FFD9` high-speed poke
/// (double clock, same N) can change the effective rate — both fall out of
/// counting CPU cycles rather than wall time.
pub const DEFAULT_BIT_PERIOD: u32 = 78 + 16 * 88;
```
*Listing 19-1. The default printer rate is a CPU-cycle period rather than a host baud setting (`crates/coco-core/src/bitbanger.rs`, lines 52–60).*

The receiver waits for the high-to-low edge, then samples halfway through every bit cell. Its first sample, half a period after the edge, checks that the start bit is still low. If the line has already returned high, the edge was a false start and the receiver silently returns to idle. This is not hypothetical: reconfiguring the PIA during ROM startup produces a low pulse of about 30 cycles. Treating that pulse as a frame would eventually deliver a phantom `$FF`.

Data samples at 1.5 through 8.5 bit periods build the byte. The sample at 9.5 periods must see a high stop bit; a low value increments the framing-error counter and discards the byte. Sampling at cell centers tolerates modest differences between the sender's delay loop and the decoder period, while counting emulated cycles keeps the result deterministic.

```rust,ignore
while sample < TOTAL_SAMPLES && elapsed >= self.sample_threshold(sample) {
    if sample == START_SAMPLE {
        if pa1_mark {
            // Glitch, not a start bit: abandon the frame
            // silently, not a framing error.
            false_start = true;
            break;
        }
    } else if sample <= DATA_BITS {
        bits |= u8::from(pa1_mark) << (sample - 1);
    } else if pa1_mark {
        self.deliver_byte(bits);
    } else {
        // Stop bit read space: framing error, discard the
        // byte, and resync from Idle.
        self.framing_errors += 1;
    }
    sample += 1;
}
```
*Listing 19-2. Mid-cell samples reject false starts and bad stop bits before delivering a byte (`crates/coco-core/src/bitbanger.rs`, lines 401–419).*

## Paper Is Not a Bitmap

A printer interpreter should not choose the paper window's resolution. If it stored a 144-dpi image, a 120-dpi print pitch would repeatedly round to different pixels, and changing export resolution would require replaying the byte stream. CoCoVM instead records abstract dot impressions in physical coordinates.

The horizontal unit is 1/3,600 inch. That denominator is the least common multiple of the DMP-105's 120, 144, and 200 dot-per-inch pitches, so their dot spacings are exactly 30, 25, and 18 units. The vertical unit is 1/432 inch, making the supported 1/6-, 1/8-, 1/12-, and 7/72-inch feeds integers as well. These are software coordinates chosen from the documented motions, not claims about a stepper motor's smallest physical movement.

![Printer marks use exact integer coordinates independent of the paper window's pixels.](images/fig-19-02-paper-coordinates.svg)
*Figure 19-2. Printer marks use exact integer coordinates independent of the paper window's pixels.*

`Paper` maps each occupied vertical row to a vector of horizontal positions. Repeated strikes remain repeated entries, which lets a renderer darken overprinted dots instead of losing bold and double-strike effects. A `BTreeMap` makes a visible vertical interval cheap to visit without scanning the whole roll. Every mark also expands a dirty-row range; the window can repaint only the affected band and then clear the hint. The paper contents, unlike that repaint hint, survive snapshots.

This structure also gives paper a useful definition of “used.” Its extent is the greatest marked row, not the position of an imaginary sheet in a printer mechanism. Feeding blank lines moves the interpreter's head without allocating empty rows. A program can advance to the next form, print one dot, and pay only for the marked rows. Export still includes the blank distance because the dot's absolute `y` coordinate carries it.

The head position and paper marks have different overflow policies. Head movement saturates instead of wrapping, so a malicious stream of carriage-free text cannot return to the left margin by integer overflow. Marks beyond the eight-inch print zone are dropped at the interpreter boundary. The paper container itself remains neutral: it records any coordinate a printer gives it and does not know the platen width.

The model stops at impressions. It knows nothing about green bars, sprocket holes, page perforations, or antialiasing. That separation lets two printer grammars share one paper roll and lets a headless test inspect dots without constructing a GUI.

## The DMP-105: Twelve Dots at a Time

The DMP-105's character cell is twelve dot positions wide: nine for a glyph and three for spacing. Seven body rows plus a descender row form a character. Normal, compressed, and condensed pitches keep that twelve-position cell but change its physical spacing, producing 960, 1,152, or 1,600 dot positions across the eight-inch print area.

Ordinary control bytes move the head, select graphics, toggle underline, or repeat a byte. Escape sequences choose the pitch, elongation, bold printing, line-feed distance, newline behavior, an absolute head position, and a stored carriage direction. Direction is retained for compatibility but has no visible effect because there is no moving physical head whose travel direction could change the result.

The parser assembles fixed-length sequences before applying them. A selector not supported by the verified grammar is consumed and ignored. Graphics mode narrows the accepted escape set so an ordinary graphics byte cannot accidentally switch a text style. Elongation doubles the column step; bold adds a second adjacent strike. Seven-pin graphics interpret bits 0 through 6 as vertical dots and bit 7 as a data marker.

```rust,ignore
match selector {
    esc::ELONGATE_START => self.elongation = true,
    esc::ELONGATE_END => self.elongation = false,
    esc::POSITION => {
        self.position_head(u16::from_be_bytes([ops[0], ops[1]]));
    }
    esc::PITCH_NORMAL => self.pitch = Pitch::Normal,
    esc::PITCH_CONDENSED => self.pitch = Pitch::Condensed,
    esc::NL_CR_ONLY => self.nl_mode = NlMode::CrOnly,
    esc::NL_CR_LF => self.nl_mode = NlMode::CrLf,
    esc::PITCH_COMPRESSED => self.pitch = Pitch::Compressed,
    esc::LF_PITCH_1_12 => self.lf_pitch_units = LF_PITCH_1_12,
    esc::BOLD_START => self.bold = true,
    esc::BOLD_END => self.bold = false,
    esc::LF_PITCH_1_6 => self.lf_pitch_units = LF_PITCH_1_6,
    esc::LF_PITCH_1_8 => self.lf_pitch_units = LF_PITCH_1_8,
    // ...
    _ => {}
}
```
*Listing 19-3. A completed DMP-105 escape sequence changes interpreter state (`crates/coco-core/src/dmp105/protocol.rs`, lines 153–186, excerpted).*

The exact glyph ROM is unavailable. CoCoVM's font is an artistic approximation shaped to the documented metrics, not a verified reproduction of the printer's letterforms. Exact BUSY timing and some European character mappings are also outside the verified model. One source conflict remains visible in the code: graphics line feed follows the explicit 7/72-inch command description, while an incompatible ratio elsewhere in the manual lacks enough evidence to choose it.

## The DMP-130: Two Languages in One Printer

The DMP-130 begins in a Tandy grammar, data-processing mode, pica pitch, the US country set, and an eleven-inch form. Its interpreter can also speak an IBM-style grammar. This is more than a second table of escape codes: the two grammars assign different operand lengths and meanings, so the incremental parser chooses a grammar before it knows how many bytes complete a command.

The printer adds elite and condensed spacing, proportional text, italics, super- and subscripts, tabs, margins, form length, country substitutions, and three graphics densities. Default tabs fall every eight columns, but tab stops are stored as physical positions. A pitch change after setting tabs therefore does not move the stops. Underlining a tab draws through the physical span rather than printing a row of spaces.

Three modes organize those features. Data-processing mode supplies the familiar line-printer behavior. Word-processing mode enables the richer text path. Graphics mode interprets incoming data as pin patterns and moves at 60, 120, or 240 columns per inch, according to the selected command. The mode is state, not a different output device: all three eventually deposit impressions on the same roll.

Country codes are another parser concern rather than a font switch in the frontend. The interpreter stores a country selection from the documented range 32 through 42 and maps the affected byte positions before rasterization. IBM character set 1 and set 2 similarly change byte-to-character mapping. This ordering matters because styling a glyph and choosing which glyph a byte names are separate operations.

Near-letter-quality mode prints an expanded 19-column by 18-row form. Its half-dot placement and condensed spacing require finer arithmetic than the shared paper grid alone provides, so the interpreter carries an internal fixed-point denominator and rounds only when it commits impressions to `Paper`. As with the DMP-105, the command tables and metrics are sourced, but the dot patterns are artistic approximations. The country and IBM character tables select the intended characters; they do not turn the approximated font into the printer's ROM.

The DMP-130 buffers text until a printing control code arrives. This matters to snapshots and tests: receiving a printable byte changes printer state without necessarily changing paper immediately. A carriage return, line feed, form action, or other print trigger commits the buffered row with its accumulated styles.

Tabs illustrate why a printer emulator needs physical layout rather than a terminal-style character grid. A default tab at column 8 is converted to a paper position under the current settings. Later condensed or wide text travels to that same position, even though a terminal would count a different number of cells. Margins and the eight-inch right limit are positions for the same reason. The exact fixed-point arithmetic lets the interpreter combine these commands without accumulating a fractional-dot error across a line.

## From Abstract Dots to Fanfold Paper

The paper renderer is a pure transformation with no `egui` dependency. It maps the abstract coordinates to a 144-dpi, 9.5-by-11-inch fanfold page. The central printable body is eight inches wide, flanked by half-inch tractor strips. Sprocket holes repeat every half inch, page perforations cross the roll, and optional half-inch green bars sit behind the ink. These dimensions are a plausible presentation of period paper, not a specification of either printer.

`TODO(screenshot): Capture the CoCoVM printer paper window after Color BASIC LLIST prints a short program, showing fanfold tractor strips, sprocket holes, and green-bar paper at default settings.`

*Figure 19-3. The printer paper window after an `LLIST`, showing the modeled fanfold sheet.*

Export uses the same renderer as the window. It can produce individual PNG pages, a PDF, or a roll image. A background worker streams one page at a time instead of rasterizing the entire roll at once. Each job is checked against a 32 MiB working-memory budget; the UI permits at most two concurrent exports and budgets a separate 16 MiB paper snapshot per job. Progress and cancellation cross back to the window without making the emulation thread encode images.

Rasterization adds presentation in a fixed order: paper and bars first, then tractor details and perforations, and finally ink. Ink therefore remains legible over a green band, while holes never erase a dot from the abstract model. Changing the green-bar option or export format reruns only this pure transformation. It cannot alter the printer interpreter, and opening the window cannot influence guest timing.

The limits are part of the design, not merely frontend polish. An emulated program can print forever, and a long roll at 144 dpi is large. Page streaming bounds transient memory while the paper model's row index keeps the source sparse. The result is still deterministic: rendering reads an immutable snapshot, so new printer output cannot change a page halfway through export.

## A UART in the Cartridge Slot

The Deluxe RS-232 Pak replaces the ROM delay loop with a MOS 6551 ACIA. Its four registers occupy `$FF68` through `$FF6B`. A 1.8432 MHz crystal supplies the serial clock. The Pak can also carry a 4 KiB EPROM.

Try switching the Multi-Pak to a different slot. You can still read the ACIA because it decodes addresses outside the `SCS*` window. To fetch the Pak's ROM or receive its cartridge interrupt, you have to select its slot with the CTS bits. [Chapter 17, *Cartridges and the Multi-Pak Interface*](ch17-cartridges-and-the-multi-pak.md) explains the two selectors.

![The 6551 ACIA maps receive/transmit data, status/reset, command, and control onto four addresses.](images/fig-19-04-acia-registers.svg)
*Figure 19-4. The 6551 ACIA maps receive/transmit data, status/reset, command, and control onto four addresses.*

`$FF68` reads the receive-data register and writes the transmit-data register. `$FF69` reads status, while a write performs a programmed reset regardless of the value. `$FF6A` holds command options such as parity, echo, transmitter control, and receive-interrupt enable. `$FF6B` selects baud rate, word length, and stop bits.

The status byte reports parity error, framing error, overrun, receive-data full, transmit-data empty, data-carrier detect, data-set ready, and IRQ. Reads and writes have side effects. Reading receive data clears its full and error bits. Reading status clears armed interrupt sources and the IRQ output. Writing transmit data clears the empty bit and starts a frame when the transmitter is idle.

Frame time comes from the ACIA configuration rather than the CPU's serial delay. CoCoVM counts a start bit, five through eight data bits, optional parity, and one or two stop bits, then combines that count with the selected crystal divider and converts the result to CPU cycles.

```rust,ignore
fn frame_bits(&self) -> u32 {
    START_BITS + self.word_length() + u32::from(self.parity_enabled()) + self.stop_bits()
}

/// CPU cycles for one RX/TX frame at the current baud/word-length/parity
/// /stop-bits: `frame_bits * divider * `[`BAUD_CLOCK_DIVISOR`]` * `[`CPU_HZ`]`
/// / `[`ACIA_CRYSTAL_HZ`]`` (u64 math to avoid overflow/rounding).
pub(super) fn cycles_per_frame(&self) -> u32 {
    let frame_bits = u64::from(self.frame_bits());
    let divider = u64::from(self.baud_divider());
    let cycles = frame_bits * divider * BAUD_CLOCK_DIVISOR * CPU_HZ / ACIA_CRYSTAL_HZ;
    cycles as u32
}
```
*Listing 19-4. ACIA frame duration follows the crystal divider and selected frame format (`crates/coco-core/src/acia6551/frame.rs`, lines 116–128).*

The host side offers loopback, TCP, and pseudo-terminal endpoints. They are nonblocking so a disconnected terminal cannot stop the VM. Loopback is useful for deterministic tests; TCP connects the emulated serial stream to another process; a PTY lets Unix terminal software open a familiar device path.

Watch the transmit-data-empty flag. When the ACIA starts a frame, it takes the byte from the data register and sets the flag. Software can already queue the next byte. The host endpoint receives the first byte only after its frame timer expires, so a fast host socket still has to wait for a 300-baud guest connection.

Interrupt behavior follows register state rather than endpoint type. Receive-data-full, transmit-data-empty, and modem-input conditions arm sources according to the command register. The Pak drives `CART*` from the ACIA's interrupt output. The selected Pak's signal reaches PIA1 CB1, which can request FIRQ. A status read acknowledges the armed sources; merely reading receive data clears its data and error flags but does not independently clear every possible IRQ cause.

The model moves whole bytes at frame boundaries, not individual wire levels. It does not synthesize parity or framing errors from host bytes, internal echo returns a complete byte, and the 6551's special 1.5 stop bits for five-bit words are approximated as two. Modem-input edges are sampled on device ticks, CTS is treated as asserted, and a PTY does not provide a physical attachment's DCD behavior. These boundaries preserve software-visible pacing and interrupts without claiming an electrical RS-232 simulation.

## A Clock in Sixteen Nibbles

The Disto 4-N-1 presents an OKI MSM6242 real-time clock in the cartridge SCS window. `$FF50` is the nibble-wide data port. A write to `$FF51`, `$FF52`, or `$FF53` selects one of sixteen chip registers; only the low nibble of the latch matters. Reads from `$FF52` and `$FF53` return bit 7 clear, meaning the unmodeled Centronics half of the card is never busy.

![An address latch selects one of the MSM6242's twelve BCD time digits, weekday register, and three control registers for access through the data port.](images/fig-19-05-msm6242-nibbles.svg)
*Figure 19-5. An address latch selects one of the MSM6242's twelve BCD time digits, weekday register, and three control registers for access through the data port.*

Registers 0 through 11 are pairs of binary-coded-decimal digits: seconds, minutes, hours, day, month, and two-digit year, units first. Register 12 is weekday. Registers 13 through 15 are control D, E, and F. Software selects a nibble, then reads or writes `$FF50`; a driver can walk the digits without moving a multi-byte binary value through the bus.

Nibble registers create a consistency problem around rollover. A driver might read the seconds units immediately before the minute changes, then read the seconds tens and minute digits afterward. Control D's HOLD bit solves that problem by taking a stable visible snapshot. The driver can read or rewrite several digits against one instant, then release HOLD. The modeled running clock never pauses during that interval.

The clock cannot advance from emulated CPU cycles. A paused debugger would make it late, while double-speed execution would make it fast. Instead the frontend injects a host time source. The chip exposes `now() + offset`; writing time digits adjusts the offset, so NitrOS-9 `setime` sticks without disconnecting the clock from elapsed real time.

```rust,ignore
/// The clock's current absolute time in epoch seconds (ignoring HOLD,
/// which only freezes the register-file view).
fn current_secs(&mut self) -> i64 {
    match self.stopped {
        Some(secs) => secs,
        None => (self.now)().to_secs() + self.offset_secs,
    }
}

/// The time the register file exposes: the HOLD snapshot if one is live.
fn visible_secs(&mut self) -> i64 {
    match self.held {
        Some(secs) => secs,
        None => self.current_secs(),
    }
}
```
*Listing 19-5. The MSM6242 separates running time from the snapshot visible while HOLD is set (`crates/coco-core/src/rtc/msm6242.rs`, lines 121–136).*

HOLD freezes the visible register set so a seconds rollover cannot split a multi-nibble read, but the underlying clock continues. STOP freezes the clock itself; releasing it discards the host time that elapsed while stopped. A snapshot cannot serialize the injected closure, so restore installs a placeholder and the frontend reinjects the real source. CoCoVM deliberately differs from MAME by honoring writes to time registers: dropping them would make the real chip's guest-visible `setime` behavior impossible.

The offset is saved with the chip, but the host source is not. That distinction preserves a guest-set time across suspend and resume while still allowing the frontend to replace the process-specific closure. It also makes tests independent of the real wall clock: they inject a controllable source, advance it by an exact number of seconds, and inspect the resulting nibbles. The same design serves the desktop without putting `std::time` inside `coco-core`.

## Verification from Waveform to Driver

The bit-banger tests feed the receiver timed line levels and check the decoded bytes, framing errors, false starts, and the startup glitch. With the ROM assets installed, `tests/bitbanger_boot.rs` runs `LLIST` under BASIC and checks the program text byte for byte.

Now compare `tests/bitbanger_os9.rs`. NitrOS-9 boots in high-speed mode, but its `/p` driver doubles the delay to 2,972 cycles per bit. The clock runs twice as fast and the loop takes twice as many cycles, so the line still runs at about 600 baud. The test sets the receiver to that longer period and checks the bytes from `echo hello >/p`.

`tests/dmp105_boot.rs` connects the real ROM's `LLIST` path to a DMP-105, prints `10 PRINT "HELLO"`, and checks that the paper contains a plausible single row of dots. It verifies the integration boundary—ROM waveform, decoder, grammar, and paper—not the approximated shape of every glyph.

The RS-232 tests cover loopback receive-data status, clearing behavior, the cartridge FIRQ path, and a real localhost TCP round trip. RTC tests follow the NitrOS-9 `clock2_disto4` driver's nibble access pattern and check digit writes, `setime`, HOLD, STOP, direct cartridge routing, and Multi-Pak routing. They do not boot NitrOS-9 in that test file, so the evidence is the driver's access contract plus the component and bus tests, not a claim of a live OS boot.

The remaining qualifications are intentional and visible: approximated printer glyphs, byte-level rather than electrical ACIA transport, incomplete physical modem signals, an unmodeled Centronics port, and printer behaviors for which the available sources disagree. You can check a printer's line spacing against its manual even when the shape of a printed letter remains uncertain.

`LLIST` now has a complete path: timed PIA edges become bytes, bytes become commands, commands become coordinate-space impressions, and a bounded renderer turns those impressions into paper. The ACIA shows the same timing problem solved by dedicated hardware, while the MSM6242 shows why some time must come from outside the CPU altogether. [Chapter 20, *The Frontend: Windows, Frames, and Real Time*](ch20-the-frontend.md) moves to that outside world: the desktop run loop that advances, pauses, displays, and coordinates the virtual machine.
