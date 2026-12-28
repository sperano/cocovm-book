# The PIAs: Keyboard, Joysticks, and the Lines Between

Press `A` at the Color BASIC prompt. Nothing in the key closes a circuit directly to the processor, and there is no keyboard controller waiting with an ASCII code. The key joins one row to one column in a switch matrix. Software selects columns, reads rows, decides whether the closure is new, and eventually turns a matrix position into a character.

The joysticks take an even less direct route. They do not have readable position registers. Software selects one of four potentiometers, drives a voltage through the sound DAC, and observes one comparator bit. The fire buttons borrow keyboard row wires. Cassette data, printer status, sync pulses, sound selection, and legacy video mode lines all pass through the same two chips.

Those chips are MC6821 Peripheral Interface Adapters, or PIAs. Their job is modest: two eight-bit ports and two control lines apiece. Their connections make them the seam between software and much of the machine. By the end of this chapter, you can follow a PIA access from `$FF00` or `$FF20` to a physical function, explain how a host key becomes a ROM-visible press, and account for both ordinary and high-resolution joystick readings.

## A Two-Sided Adapter

An MC6821 has two nearly independent sides, A and B. Each side owns an eight-bit peripheral port, a data direction register, a control register, a C1 input, and a C2 control line. Four CPU addresses expose the two sides:

| Register offset | Control bit 2 clear | Control bit 2 set |
| --- | --- | --- |
| 0 | Data direction register A | Peripheral data register A |
| 1 | Control register A | Control register A |
| 2 | Data direction register B | Peripheral data register B |
| 3 | Control register B | Control register B |

The apparent overlap is deliberate. CRA bit 2 chooses whether offset 0 reaches DDRA or the port-A data register; CRB bit 2 does the same for offset 2. A one in a DDR bit makes the corresponding port pin an output. A zero makes it an input. Reading the data register combines the output latch on output pins with the live external level on input pins.

![Each MC6821 side selects a DDR or data register and couples one edge input and one control line to an eight-bit port.](images/fig-09-01-mc6821-register-model.svg)
*Figure 9-1. Each MC6821 side selects a DDR or data register and couples one edge input and one control line to an eight-bit port.*

C1 is an edge-sensitive input. Control bit 1 selects falling or rising edges; bit 0 enables that side's interrupt output. A matching transition sets control bit 7. The flag remains set until software reads that side's peripheral data register. Merely reading the control register reports the flag without clearing it. The two sides' enabled flags share the chip's interrupt output.

That read side effect reaches into the emulator's bus interface. An ordinary `Bus::read` cannot take `&self`, because reading a PIA data register changes the PIA. CoCoVM gives the debugger a separate `peek` path that calculates the same pin value without acknowledging an interrupt. A debugger memory window should not make a waiting interrupt disappear.

```rust,ignore
pub fn set_c1(&mut self, level: bool) {
    let transitioned = self.c1_level != level;
    self.c1_level = level;
    if !transitioned {
        return;
    }
    let rising_selected = self.control & cr::C1_EDGE_HIGH != 0;
    if level == rising_selected {
        self.control |= cr::C1_FLAG;
    }
}

fn irq(&self) -> bool {
    self.control & cr::C1_FLAG != 0 && self.control & cr::C1_IRQ_ENABLE != 0
}
```
*Listing 9-1. A C1 flag latches only on the selected transition and asserts an interrupt only when enabled (crates/coco-core/src/pia.rs, lines 72–89).*

```rust,ignore
fn read_side(port: &mut PIAPort) -> u8 {
    if port.control & cr::DDR_ACCESS != 0 {
        // Reading the peripheral data register clears the interrupt flags.
        port.control &= !(cr::C1_FLAG | cr::C2_FLAG);
        port.data()
    } else {
        port.ddr
    }
}
```
*Listing 9-2. The control register selects DDR or data access, and a data read acknowledges both stored flags (crates/coco-core/src/pia.rs, lines 120–128).*

CoCoVM models the C2 mode the CoCo uses: a static set/reset output whose level comes from control bit 3. It stores the C2 flag, but does not model C2 as an interrupt input. It also leaves out the MC6821's C2 handshake and pulse-output modes. Those omissions are explicit in `pia.rs`; software that depends on them is outside the current model.

### Programming a Port Without Moving a Wire

The DDR/data selection prevents an initialization problem. After reset, software needs to describe which pins are outputs before it drives them, yet the direction register and data latch share an address. A typical sequence writes the control register with bit 2 clear, writes the DDR through the port address, then sets control bit 2 and writes the data latch through that same address. Later reads of the port address return pins rather than the DDR until software changes the selector again.

The output latch and the pins are not interchangeable. Writing a one into the latch does not drive a pin whose DDR bit remains zero. Reading that pin returns the external input instead. Conversely, an output-configured pin reads the latch even if a connected circuit would prefer another level. `PIAPort::data` expresses the split bit by bit:

```rust,ignore
fn data(&self) -> u8 {
    (self.output & self.ddr) | (self.input & !self.ddr)
}
```
*Listing 9-3. A data-register read combines the latch on output pins with the outside world on input pins (crates/coco-core/src/pia.rs, lines 65–70).*

This distinction appears throughout the machine. PIA1's DAC is meaningful on the pins software configured as outputs. The CoCo Max III trigger observes the actual PA0–PA3 pin nibble, so changing DDRA can create an edge without changing the output latch. The bit-banger treats an input-configured transmit pin as an idle high line. A model that stored only “the port byte” would miss all three cases.

Mirroring adds one more detail. `$FF00`, `$FF04`, `$FF08`, and so on through `$FF1C` all reach PIA0 side A's shared DDR/data address. The same pattern applies to every register and to PIA1 beginning at `$FF20`. CoCoVM masks the register number with `0x03`, matching the incomplete address decode. Software may use the first four addresses by convention, but the mirrors remain part of the bus.

## Two PIAs, Many Jobs

The chips appear in mirrored address ranges. PIA0's four registers repeat from `$FF00` through `$FF1F`; PIA1 repeats from `$FF20` through `$FF3F`. The low two address bits select the register.

![PIA0 carries keyboard, joystick, and sync signals while PIA1 carries the DAC, cassette, video, printer, cartridge, and sound controls.](images/fig-09-02-coco-pia-pin-assignments.svg)
*Figure 9-2. PIA0 carries keyboard, joystick, and sync signals while PIA1 carries the DAC, cassette, video, printer, cartridge, and sound controls.*

The code at the pinned commit supports the following assignments. Some pins have more than one job because the circuit deliberately shares them.

| Chip and pin | CoCo connection |
| --- | --- |
| PIA0 PA0–PA6 | Keyboard row senses; joystick buttons also pull PA0–PA3 low |
| PIA0 PA7 | Joystick comparator output |
| PIA0 PB0–PB7 | Active-low keyboard column strobes |
| PIA0 CA1 | Horizontal sync interrupt input |
| PIA0 CB1 | Field sync interrupt input |
| PIA0 CA2 | Joystick axis select, SEL1: low X, high Y |
| PIA0 CB2 | Joystick port select, SEL2: low right, high left |
| PIA1 PA0 | Cassette data input |
| PIA1 PA1 | Bit-banger serial output |
| PIA1 PA2–PA7 | Six-bit DAC for sound, cassette output, and joystick comparison |
| PIA1 PB0 | Printer BUSY input |
| PIA1 PB1 | Single-bit sound output |
| PIA1 PB2 | RAM-size sense on CoCo 1 and CoCo 2 |
| PIA1 PB3, PB4, PB5–PB7 | VDG color-set and graphics-mode controls |
| PIA1 CA2 | Cassette motor relay |
| PIA1 CB1 | Cartridge interrupt input |
| PIA1 CB2 | Sound enable |

This is not a promise that every electrical nuance of every pin is modeled. `bus/pins.rs`, video mode code, audio routing, cassette timing, and sync code collectively establish the table. Unused input pins float high in the model. PIA1 PB0 is driven low when the emulated printer path is ready, and PIA1 PB2 behaves as the ROM's memory-size probe expects on CoCo 1 and CoCo 2. On the CoCo 3 that pin floats high.

[Chapter 8, *Keeping Time*](ch08-keeping-time.md) followed horizontal and field sync into PIA0 CA1 and CB1. PIA0's interrupt output reaches IRQ; PIA1's reaches FIRQ. The PIA is therefore both ordinary I/O and an interrupt controller, with the data-register read serving as its acknowledgement.

## Seven Rows, Eight Columns

Fifty-six intersections fit into seven row wires and eight column wires, and the CoCo 3 wires all of them. Its 57 keycaps include two SHIFT keys that share one matrix position. The CoCo 1 and CoCo 2 leave the ALT, CTRL, F1, and F2 positions unconnected and have 53 keycaps. PIA0 port B normally holds all columns high. To test a column, software drives its PB line low and reads PIA0 port A. A held key connects that low column to its row, pulling the corresponding PA bit low. PA7 is not an eighth keyboard row; it belongs to the joystick comparator.

![The CoCo keyboard joins one of eight active-low column strobes to one of seven active-low row senses.](images/fig-09-03-keyboard-matrix.svg)
*Figure 9-3. The CoCo keyboard joins one of eight active-low column strobes to one of seven active-low row senses.*

CoCoVM stores each row as an eight-bit pressed-key mask. `sense` inverts the strobe so selected columns become ones, then clears every row bit with at least one pressed key in a selected column.

```rust,ignore
pub fn sense(&self, strobe: u8) -> u8 {
    let selected = !strobe; // 1 = column currently strobed low
    let mut pa = 0xFF;
    for (r, &pressed) in self.rows.iter().enumerate() {
        if pressed & selected != 0 {
            pa &= !(1 << r);
        }
    }
    pa
}
```
*Listing 9-4. The matrix sense operation converts pressed intersections and active-low strobes into active-low row inputs (crates/coco-core/src/keyboard.rs, lines 96–107).*

Selecting more than one column is valid. If any pressed intersection joins one of those columns to a row, that row reads low. The model does not simulate switch bounce or diode-less matrix ghosting; it represents the logical closures presented by the frontend.

Consider `A`, at PA0/PB1. With no selected column, port B holds `%11111111` and port A reads `%11111111`. To test PB1, software writes `%11111101`. `sense` inverts that to `%00000010`; the pressed mask for row 0 overlaps it, so PA0 falls and the result becomes `%11111110`. Selecting PB2 instead produces no overlap and the row returns high.

The direction matters. Port B is the stimulus and port A is the observation. Treating both as symmetric matrix coordinates is enough to draw Figure 9-3 but not enough to emulate the PIA accesses. Software can strobe all columns low with `$00`, as a quick “is any key down?” test, then scan individual columns to identify it. A single read can also report several low rows when keys in the selected column are held together.

The matrix has no ASCII and no inherent priority. If two closures are visible, the ROM decides which it accepts and in what order. Modifier closures are ordinary intersections too: SHIFT is PA6/PB7, not a separate host-side flag. CoCoVM's symbolic translator presses SHIFT in the matrix alongside the requested key, allowing software that reads raw rows to see both.

The matrix position is not a character. `A` occupies row 0, column 1 whether software wants lowercase or uppercase. The SHIFT closure changes how the ROM interprets it. CoCo punctuation follows the printed legends rather than a modern host keyboard: apostrophe is SHIFT-7, `*` is SHIFT-`:`, and `=` is SHIFT-`-`. `char_key` returns both the matrix position and the required SHIFT state.

```rust,ignore
let (pos, shift) = match c {
    '@' => (AT, false),
    '0'..='7' => ((4, c as u8 - b'0'), false),
    '8' => ((5, 0), false),
    '9' => ((5, 1), false),
    '!' => ((4, 1), true),
    // ...
    '\'' => ((4, 7), true),
    '(' => ((5, 0), true),
    ')' => ((5, 1), true),
    // ...
    '\n' | '\r' => (ENTER, false),
    _ => return None,
};
```
*Listing 9-5. Symbolic input translates a character into a physical closure plus the CoCo's SHIFT semantics (crates/coco-core/src/keyboard.rs, lines 120–150, excerpted).*

Color BASIC's `KEYIN` routine scans the matrix and re-reads it for debounce. CoCoVM does not replace that ROM work with a character queue. A host key changes the emulated matrix, and the ROM observes the same PIA reads that a real keyboard produces. The end-to-end keyboard test boots the CoCo 3 ROM, holds and releases matrix positions across fields, and checks that `A`, then `ABC`, appear on the text screen.

## A Press Long Enough to Notice

A host can paste text much faster than the emulated ROM scans it. Holding every pasted key for a fixed amount of host time is fragile: a paused CPU sees none of it, while a fast target might see repeated presses. CoCoVM instead counts relevant CPU reads.

Every PIA0 port-A data read calls `note_read` with the current port-B strobe. Each low column increments its own wrapping counter. A queued tap records the counter for its column when the hold begins. It stays held for a minimum number of fields and until three later reads of that column: the `KEYIN` scan, its debounce re-read, and the following scan. The gap likewise lasts for a minimum and until one scan sees the release. A timeout lets the queue make progress when software does not scan the keyboard at all.

```rust,ignore
fn phase_done(&self, kb: &kbd::Keyboard, fields: u8, min_fields: u8, reads: u32) -> bool {
    let seen = kb
        .column_reads(self.current.pos.1)
        .wrapping_sub(self.reads_at_phase_start);
    fields >= min_fields && (seen >= reads || fields >= TYPE_SCAN_TIMEOUT_FIELDS)
}
```
*Listing 9-6. Type-ahead couples minimum field timing to proof that the CPU scanned the key's column (crates/coco-egui/src/typeahead.rs, lines 132–139).*

The read count is deliberately outside serialized machine state. It describes what the host delivery mechanism has observed, not a latch or counter in the Color Computer. Snapshots preserve the matrix closures, but a restored machine need not reproduce a frontend queue's bookkeeping as if it were hardware.

One queued tap passes through three phases. Idle removes the next entry and presses its key and modifiers. Hold reasserts those closures each field while checking the key column's count. When the required reads arrive, the state machine releases the entire chord and records a new count. Gap waits for the release scan before returning to idle. The next tap cannot overlap it, which prevents a repeated character from becoming one long press.

This is more conservative than sending a key-down for one desktop frame. A field contains many CPU instructions, but the target may have interrupts masked, may be executing a long routine that never scans, or may be paused in the debugger. The scan counter ties progress to the only observation that proves the guest could have noticed. The field minimum keeps the transition from collapsing into several reads within one tight polling loop; the timeout prevents a program with no keyboard scanner from blocking remote control forever.

The host paste path and the remote `type_text` control use this mechanism. Both become matrix activity rather than injected screen text or calls into BASIC. The remote queue intentionally continues when the desktop window loses focus because an external controller owns it. Host-held keys and the host paste queue do not: focus loss releases their matrix state so a swallowed key-up event cannot leave a key stuck.

### Positional and Symbolic Input

Positional mode maps a host physical key to a matrix position. The host minus key lands on the CoCo's colon position, for example, because that is where the corresponding key sits in the adopted layout. This is useful for software that treats the keyboard as controls rather than text.

Symbolic mode starts from the produced character and uses `char_key`, so typing `?` creates the CoCo `/` plus SHIFT closures. Control keys that produce no text still map positionally. In both modes, Home means CLEAR, and the backtick key is a second CLEAR binding for laptops without Home. Backspace also maps to the left-arrow key.

TODO(screenshot): Capture the F10 key-layout window for a default CoCo 3 machine, showing the CoCo keycaps and their host-key labels in positional mode.

The help window is a display-only capture and needs a desktop session, so Figure 9-5 remains for the owner to supply. The behavior beneath it is covered without a display: keymap tests check both CLEAR bindings, input tests check focus loss, and keyboard-help layout tests check the key rows and labels.

## An Analog Value Through One Bit

The stock joystick contains two potentiometers. Moving the stick changes resistance on X and Y. The CoCo selects a port and an axis, applies the six-bit DAC level, then reads a comparator on PIA0 PA7. The comparator is high while the DAC is at or below the selected pot value. Software changes the DAC and repeats the test to find the transition.

![Successive comparisons of the six-bit DAC narrow the selected joystick pot to one of 64 levels.](images/fig-09-04-joystick-successive-approximation.svg)
*Figure 9-4. Successive comparisons of the six-bit DAC narrow the selected joystick pot to one of 64 levels.*

The ROM or a game may sweep levels or use successive approximation; the hardware exposes only the comparison, not an algorithm. Figure 9-4 shows the latter: test 32, keep the upper or lower half, then test the midpoint again. Six decisions locate one of 64 DAC levels. Whatever search it uses, software must also set CA2 and CB2:

| CB2 (SEL2) | CA2 (SEL1) | Selected input |
| ---: | ---: | --- |
| 0 | 0 | Right X |
| 0 | 1 | Right Y |
| 1 | 0 | Left X |
| 1 | 1 | Left Y |

The emulator stores each pot at ten-bit resolution, 0 through 1,023, because high-resolution interfaces need it. The stock path discards the low four bits and compares the six-bit DAC with the upper six. Equality reads high.

Suppose the selected pot's stock value is 45. A successive-approximation reader can try 32 first and observe high, eliminating 0 through 31. It tries 48 and observes low, eliminating 48 through 63. Trials at 40, 44, 46, and 45 leave 45 as the transition: high at 45 and low at 46. A linear sweep reaches the same answer after more comparisons. The PIA does not know which search is under way; each read calculates only the current truth of `dac <= pot`.

Changing selection is a control-register operation rather than a data-port write. CA2's static level chooses X or Y, and CB2 chooses right or left. Because C2's level lives in CRA or CRB, code must preserve the other control bits when changing it. Accidentally clearing bit 2 while selecting an axis would switch the next `$FF00` access from port data to DDRA—a compact demonstration of why a PIA control byte cannot be treated as a plain mux number.

```rust,ignore
let mut pa = self.keyboard.sense(self.pia0.b.output);
pa &= !self.joysticks.button_rows();
let (stick, axis) = self.joystick_mux();
let dac = (self.pia1.a.output & 0xFC) >> 2;
if self.joysticks.compare(stick, axis, dac) {
    pa |= COMPARATOR_BIT;
} else {
    pa &= !COMPARATOR_BIT;
}
```
*Listing 9-7. A PIA0 port-A sample combines keyboard rows, fire buttons, and the selected pot's comparator (crates/coco-core/src/bus/pins.rs, lines 18–29, excerpted).*

Fire buttons take the shorter route. Right button 1, left button 1, and the CoCo 3's two second buttons pull PA0, PA1, PA2, and PA3 low respectively. They do so regardless of the keyboard strobe. A program that tests a joystick button is therefore reading a keyboard row with every column deselected, not consulting a joystick status register.

### Try the Stock Path

At a Color BASIC prompt, enter:

```basic
10 PRINT JOYSTK(0)
20 GOTO 10
```

Move the configured host joystick or pointer and watch the printed value change. The number is the ROM's result after driving the PIAs and DAC. It is not a frontend value copied into BASIC. Change the selected port to a high-resolution interface and software written for that interface can distinguish more pot positions, though `JOYSTK` itself still follows the stock ROM path.

## Turning Resistance into Time

The Tandy 26-3025 and CoCo Max III high-resolution interfaces reuse the joystick port and PA7 comparator, but turn the pot resistance into an RC delay. Software triggers a one-shot, counts until its output saturates, and derives position from elapsed time. CoCoVM follows MAME's `coco_tandy_hires_joy` and `coco_cm3_hires_joy` devices because no datasheet is available to the project.

The two interfaces differ in trigger wiring. The Tandy unit triggers from a zero value on the shared six-bit DAC. Only one Tandy unit may be installed because the DAC trigger is shared. CoCo Max III triggers when the selected port's PIA0 PA0–PA3 pin nibble becomes zero; one may sit on each port. Both observe mux changes so the charging axis follows CA2 and the selected port follows CB2.

Their modeled timing curves are linear:

| Interface | Delay at pot 0 | Additional span at pot 1,023 |
| --- | ---: | ---: |
| Tandy 26-3025 | 560 µs | 4,856 µs |
| CoCo Max III | 500 µs | 2,624 µs |

The table's span is added to its offset. The Tandy endpoints are therefore 560 microseconds and 5,416 microseconds; CoCo Max III runs from 500 to 3,124 microseconds. `duration_cycles` interpolates the ten-bit pot across that range and rounds once to the nearest normal-speed CPU cycle. At the center position, the timer is not merely the average of two stored integer endpoints: it is calculated from the full floating-point curve and then rounded.

```rust,ignore
pub fn duration_cycles(kind: HiResInterface, pot: u16) -> u32 {
    let (offset_us, span_us) = match kind {
        HiResInterface::None => return 0,
        HiResInterface::Tandy => (TANDY_OFFSET_US, TANDY_SPAN_US),
        HiResInterface::CoCoMax3 => (COCOMAX3_OFFSET_US, COCOMAX3_SPAN_US),
    };
    let duration_us = f64::from(pot) / f64::from(crate::joystick::POT_MAX) * span_us + offset_us;
    (duration_us * crate::CPU_HZ / 1_000_000.0).round() as u32
}
```
*Listing 9-8. The RC curves become slow-clock CPU-cycle durations (crates/coco-core/src/hires_joystick.rs, lines 163–174).*

The phrase *slow-clock* matters. The RC circuit runs in real time. A speed poke doubles CPU cycles per second but does not halve the capacitor's delay. `Joysticks::tick` therefore credits one timer cycle per raw CPU cycle at normal speed and one per two raw cycles at double speed. It carries an odd half-cycle into the next call rather than repeatedly truncating it. Software running at double speed executes roughly twice as many loop cycles before the same real-time one-shot expires.

Once the timer saturates, the interface substitutes a full-scale pot for the selected axis. PA7 then follows that substituted value through the familiar comparator path. This reuse is valuable in the emulator: ordinary and high-resolution devices differ inside `Joysticks::compare`, while the PIA pin sampling remains one path.

A measurement has four moving pieces. Software first selects the port and axis. It drives the interface's trigger low, which starts a timer whose duration comes from that pot. While the timer runs, the substituted value is zero and PA7 remains low even at DAC zero. Expiry marks the axis saturated; the substituted value becomes `$3F`, and PA7 becomes high for DAC values below `$3F`. Raising the trigger cancels the pending timer and clears saturation for the selected axis.

Mux changes are observable triggers, not mere labels on a later read. Switching axes during a low trigger reschedules the one-shot for the newly selected pot, using elapsed charge when appropriate. CoCo Max III also reacts when a write to PIA0 port A or its DDR changes the actual low nibble. Writing the same latch value while the pins remain unchanged does not manufacture another transition in CoCoVM.

> **Warning:** The CoCo Max III joystick-port interface is not the CoCo Max Hi-Res Input Module. The latter is a Colorware cartridge device for CoCo 1 and CoCo 2. It has an eight-bit ADC at `$FF90–$FF97`, returns the previous conversion's latched result, and has no DAC, comparator, or joystick-port wiring. A CoCo 3 cannot use that module because the GIME owns the same address range.

CoCoVM also records two differences from MAME's high-resolution one-shot wiring. It does not model MAME's mux-output re-entrancy quirk, and a fresh charge clears an already saturated axis slot. These are documented model choices, not verified hardware claims.

## Proving the Lines Meet

The verification is layered. The five focused `MC6821` unit tests cover C2 output, protection of the C2 flag bits, both C1 edge polarities, and repeated input levels. The debugger integration tests verify that a PIA peek preserves interrupt flags. Keyboard tests check active-low selection, multiple selected columns, read counters, character mapping, and the ROM-visible echo at a real CoCo 3 BASIC prompt.

`tests/joystick_bus.rs` crosses the device boundary. It writes CA2 and CB2 control values, sets the PIA1 DAC, reads PIA0 PA7, and checks equality and above-threshold cases. It also verifies that fire buttons pull rows low with all columns deselected, and that both data and DDR writes can trigger CoCo Max III.

The high-resolution tests go farther than calling the timing function. Hand-assembled 6809 programs under `tests/hires_joystick_boot/` perform the real sequence through the bus: select a mux input, drive the appropriate trigger, poll `$FF00`, and count the loop. The measured count must be monotonic with pot position and remain within a stated tolerance of `duration_cycles`. A separate speed test confirms that the same RC delay consumes about twice as many raw CPU cycles after the speed poke.

That evidence has boundaries. The timing curves come from MAME rather than a measured 26-3025 or CoCo Max III unit. Switch bounce, matrix ghosting, C2 handshake and pulse modes, and MAME's one-shot re-entrancy behavior are not modeled. The chapter can say exactly what CoCoVM does and how its executable tests constrain it; it cannot turn those gaps into hardware facts.

The key pressed at the opening now has a complete route. A host event closes one matrix position. PIA0's output latch selects its column; the input sampler pulls its row low; a mutable bus read returns that level and may acknowledge an interrupt; the ROM scans and debounces it; type-ahead waits until those reads happened. A joystick shares the same input byte, but reaches its top bit through a DAC, mux, and comparator—or through resistance measured as time.

The PIAs make these devices look like lines rather than abstractions. That is their lesson for emulator design: model the shared pins and side effects first, then let software construct keys, characters, axes, and buttons from them. In [Chapter 10, *The MC6847 VDG*](ch10-the-mc6847-vdg.md), another set of shared lines turns memory and PIA mode bits into a picture.
