# Cartridges and the Multi-Pak Interface

A cartridge can make a Color Computer appear to boot from nowhere. Switch on
the machine with a game pak inserted and its title replaces the BASIC prompt;
insert a disk controller and a new dialect of BASIC appears instead. Other
paks add serial ports, clocks, sound chips, pointing devices, and even four
more cartridge slots. The opening in the case is therefore much more than a
ROM socket. It is a short extension of the computer's buses.

That distinction matters to an emulator. A byte array is enough to begin
emulating a plain ROM pak, but it cannot express a cartridge that stops the
processor, raises NMI, owns registers, changes ROM banks, or produces sound.
Nor can it explain why a 32K dump that looks correct in a hex editor starts at
the wrong address. By the end of this chapter, you will be able to follow a
cartridge transaction from the MC6809E address bus to a pak, route it through a
Multi-Pak Interface, and see why CoCoVM represents the installed device as a
closed enum with a common interface.

## A Bus at the Edge of the Case

The cartridge connector carries the address and data buses, power, clocks,
`RESET*`, and several control lines. Five lines define most of what CoCoVM needs
from a cartridge:

- **`CTS*`** selects the external ROM window. On a CoCo 1 or 2 that window begins
  at `$C000`. The CoCo 3 normally presents the same 16K window, but INIT0
  MC1:MC0 can expose an external 32K map from `$8000` upward.
- **`SCS*`** selects cartridge I/O at `$FF40`–`$FF5F`. On the CoCo 3, INIT0 MC2
  gates this complete range.
- **`CART*`** is the cartridge interrupt input. It reaches PIA1 CB1 and the CoCo
  3 GIME's EI0 source.
- **`HALT*`** lets a cartridge stop the MC6809E at an instruction boundary. The
  FD-502 uses it while waiting for disk data.
- **`NMI*`** gives a cartridge the processor's nonmaskable interrupt. The FD-502
  gates the WD1773's INTRQ signal onto it.

The Q clock is present too. A conventional autostart pak ties `CART*` to Q, so
the cartridge input sees a stream of edges at about 895 kHz rather than a
single request. The ROM's startup path is consequently a property of the
board wiring, not a magic flag stored in its bytes.

![The cartridge connector's signals connect address selection, interrupts, and timing to a cartridge.](images/fig-17-01-cartridge-signals.svg)
*Figure 17-1. The cartridge connector's signals connect address selection, interrupts, and timing to a cartridge.*

CoCoVM does not reproduce every electrical transition. A level-driven `CART*`
device is sampled after each instruction. A Q-tied autostart pak is pulsed at
the emulator's scanline synchronization point; that is enough to exercise
PIA1 CB1 and raise GIME EI0 while avoiding nearly 895,000 events per emulated
second. `HALT*` is tested at instruction boundaries, and a pending NMI edge is
consumed once. This is an example of choosing the coarsest model that preserves
the software-visible result.

The `Cartridge` trait makes those different paths explicit:

```rust,ignore
    /// True while this cartridge ties the expansion-port CART* line to the Q
    /// clock (~895 kHz): autostart paks do this so edges drive the PIA1 CB1
    /// FIRQ path and GIME EI0 continuously. Non-autostart paks leave this
    /// false, relying instead on BASIC's cold-start `'D'`,`'K'` probe.
    fn cart_line_ties_q(&self) -> bool {
        false
    }
    /// Current level of the CART* interrupt line as driven by the device
    /// (true = asserted, active-low). The level counterpart to
    /// [`Cartridge::cart_line_ties_q`]'s Q-burst; `SystemBus::poll_cart_interrupt`
    /// converts transitions into the PIA1 CB1 edge / GIME EI0 raise.
    fn cart_interrupt(&mut self) -> bool {
        false
    }
    /// Advance the cartridge's internal clocks by `cycles` CPU cycles. Called
    /// after every instruction, and once per burned cycle while the CPU is
    /// halted so a device such as the FDC can still pace its own work.
    fn tick(&mut self, _cycles: u32) {}
    /// Sample the cartridge's crystal-clocked sound generators, such as the
    /// GMC's SN76489A, over the next `dt` seconds of wall time, returning the
    /// (left, right) level pair, 0.0-1.0 per channel. Wall time rather than
    /// CPU cycles, since a cycle timebase would let the GIME double-speed
    /// poke retune the crystal. Mixed unconditionally: these carts drive
    /// their own outputs, not the mux-gated SND pin.
    fn generator_sample(&mut self, _dt: f64) -> (f32, f32) {
        (0.0, 0.0)
    }
    /// True while the cartridge holds the CPU HALT* line low. Sampled at
    /// instruction boundaries.
    fn halt_asserted(&self) -> bool {
        false
    }
    /// Consume a pending NMI edge from the cartridge (the FD-502 gates the
    /// FDC's INTRQ onto the CPU NMI). Returns true at most once per edge.
    fn take_nmi(&mut self) -> bool {
        false
    }
```
*Listing 17-1. The principal cartridge timing and interrupt hooks (`crates/coco-core/src/cart.rs`, lines 77–113).*

Defaults matter here. Most paks do not drive most lines, so a device implements
only the hooks its hardware needs. `read` and `write` cover I/O decoding;
`rom_read` covers `CTS*`; `tick` advances independent hardware; the remaining
methods expose interrupt, DMA-like stall, and audio behavior. Side-effect-free
`peek` twins, reset and restore hooks, latched stereo output, and CoCo Max's
upper I/O window complete the actual trait.

Two open-bus values also prevent a subtle category error. An undriven `CTS*` ROM
read returns `$00`, a value established by a trace comparison with MAME. An
undriven `SCS*` I/O read returns `$FF`, like pulled-up inputs. Empty hardware is
not one universal byte.

## How a ROM Pak Starts

A plain ROM pak contains no address register. `CTS*` selects it and the address
lines select a byte. CoCoVM accepts a headerless image from one byte through
32K, rejects an empty or larger file, and fills its internal 32K image by
repeating the supplied bytes. A typical 8K dump therefore appears four times.
This mirrors the behavior used by MAME and models a board that decodes fewer
address lines than the connector provides.

Autostart is separate from mirroring. When `cart_line_ties_q` is true, the Q
edges drive the cartridge interrupt path and the firmware transfers control to
the pak. A non-autostart disk BASIC pak leaves `CART*` idle; Color BASIC instead
finds its signature during the cold-start probe. The same ROM storage can thus
participate in two different boot mechanisms.

### The 32K Half Swap

A 32K pak exposes a trap that smaller images conceal. Cartridge dumps are
ordered with the `CTS*` half first: file offset 0 belongs at `$C000`, and file
offset `$4000` belongs at `$8000` when the CoCo 3 selects its 32K external
map. A flat `address - $8000` index reverses those halves. An 8K or 16K image
still appears to work because mirroring makes both halves identical; a full
32K title can fetch data rather than its entry code and fail before drawing a
pixel.

CoCoVM expresses the GIME's mapping as an XOR of the 16K half-select bit:

```rust,ignore
/// Pak images are dumped CTS-window-first: file offset 0 is the byte at
/// `$C000`, and (for 32K carts) offset `$4000` is the byte at `$8000` once
// ...
const ROM_PAK_HALF_SWAP: u16 = 0x4000;

// ...

impl Cartridge for ROMPak {
    fn read(&mut self, _addr: u16) -> u8 {
        IO_OPEN_BUS
    }
    fn write(&mut self, _addr: u16, _val: u8) {}
    fn rom_read(&mut self, addr: u16) -> u8 {
        self.image[((addr - ROM_PAK_BASE) ^ ROM_PAK_HALF_SWAP) as usize]
    }
    fn rom_peek(&self, addr: u16) -> u8 {
        // Pure array fetch — identical to `rom_read`, no side effects.
        self.image[((addr - ROM_PAK_BASE) ^ ROM_PAK_HALF_SWAP) as usize]
    }
    fn cart_line_ties_q(&self) -> bool {
        self.autostart
    }
}
```
*Listing 17-2. Swapping the two 16K halves of a plain ROM pak (`crates/coco-core/src/cart/rompak.rs`, lines 15–16, 24, and 144–159).*

The constant is private because it describes storage layout, not a register the
guest can manipulate. `tests/cart.rs` builds a 32K image with distinct halves
and checks that `$C000` reads from the first one while `$8000` reads from the
second. That regression test is more discriminating than booting an undersized
pak, which cannot expose the mistake.

## Banked Paks

A banked pak trades simultaneous visibility for capacity. Its `$FF40` latch
selects one 16K page from an image as large as 128K. Any byte may be written;
the effective offset is `(latch × 16K) mod 128K`, so the eight possible pages
repeat when higher latch bits are set. `RESET*` returns the latch to bank 0.
The selected 16K page mirrors into both halves of the external 32K map, making
the plain pak's half-swap irrelevant.

RoboCop- and Predator-style cartridges use this circuit. The Games Master
Cartridge adds an SN76489A sound generator at `$FF41` but delegates `$FF40` and
ROM reads to the same `BankedROMPak`. Its sound hardware and the `$FF41`
collision with the DriveWire Becker port are covered in
[Chapter 14, *Sound Chips and Synthetic Speech*](ch14-sound-chips-and-synthetic-speech.md).
Here the useful design lesson is composition: the special cartridge contains
the ordinary banked cartridge rather than duplicating its image validation,
mirror fill, latch, reset, and restore behavior.

## Four Slots, Two Selectors

The Tandy Multi-Pak Interface, or MPI, is a passive four-slot expansion box.
It cannot make four devices occupy the same selected address at once, so its
register at `$FF7F` has two independent two-bit fields. Bits 1–0 choose the
slot that receives `SCS*`. Bits 5–4 choose the slot that receives `CTS*` and whose
`CART*` line reaches the computer. Software can therefore fetch ROM from one
slot while addressing registers in another.

![The Multi-Pak's `$FF7F` register routes `SCS*` separately from `CTS*` and `CART*`.](images/fig-17-02-multipak-routing.svg)
*Figure 17-2. The Multi-Pak's `$FF7F` register routes `SCS*` separately from `CTS*` and `CART*`.*

Physical slots are numbered 1 through 4; the code uses indices 0 through 3.
The front-panel switch selects one slot for both fields at power-on or reset.
Its four readback values are `$CC`, `$DD`, `$EE`, and `$FF`. Bits 7, 6, 3,
and 2 are unused and read high, which accounts for the `$CC` pattern. A
software write replaces the full register byte rather than merging nibbles.

The first software write also blocks the front switch until `RESET*`. Moving the
switch still records its new position, but it does not alter live routing.
Reset releases the block and reloads the register from that recorded position.
CoCoVM follows MAME's `m_block` state for this behavior; without the block, a
frontend switch movement could unexpectedly undo a program's deliberate split
between ROM and I/O slots.

### Selected, Broadcast, and Always Connected

Only `SCS*`, `CTS*`, and `CART*` are switched. This divides operations into three
classes:

- `$FF40`–`$FF5F` reads and writes go only to the SCS-selected slot.
- External ROM reads and `CART*` behavior go only to the CTS-selected slot.
- Raw-address decodes outside the `SCS*` window, clocks, `RESET*`, `HALT*`, `NMI*`, and
  analog audio remain common to all four slots.

The third class is easy to overlook. The Deluxe RS-232 Pak decodes its 6551
ACIA at `$FF68`–`$FF6B` directly from the address bus, and the Sound/Speech
Cartridge uses `$FF7D`–`$FF7E`. Such reads are broadcast. CoCoVM asks slots in
order until one returns a value other than `$FF`; writes reach every slot. Two
devices decoding the same raw address would contend electrically on
real hardware. The emulator chooses a deterministic first response instead of
attempting to simulate a bus fight.

```rust,ignore
impl Cartridge for MultiPak {
    /// `$FF40-$FF5F` (SCS*) routes to the SCS-selected slot only; `$FF60-$FF7E`
    /// is broadcast to every slot instead — a real MPI switches only
    /// SCS*/CTS*/CART*, not the shared address/data bus (`coco_multi.cpp:9-19`),
    /// so a device decoding raw addresses there (such as the Deluxe RS-232 Pak's
    /// ACIA at `$FF68-$FF6B`, `coco_rs232.cpp:57-62`) answers from any slot.
    fn read(&mut self, addr: u16) -> u8 {
        if (SCS_BASE..=SCS_LAST).contains(&addr) {
            return self.slots[self.scs_slot()].read(addr);
        }
        // $FF60-$FF7E: broadcast to every slot and return the first
        // non-open-bus response. Real hardware would bus-fight if two
        // plugged-in carts both decoded the same extension address; in
        // practice at most one ever does.
        self.slots
            .iter_mut()
            .map(|slot| slot.read(addr))
            .find(|&val| val != IO_OPEN_BUS)
            .unwrap_or(IO_OPEN_BUS)
    }

    fn write(&mut self, addr: u16, val: u8) {
        if (SCS_BASE..=SCS_LAST).contains(&addr) {
            self.slots[self.scs_slot()].write(addr, val);
            return;
        }
        // $FF60-$FF7E: every slot sees the write (see `read`'s comment) —
        // whichever cart(s) decode this address react to it.
        for slot in &mut self.slots {
            slot.write(addr, val);
        }
    }
```
*Listing 17-3. Selected `SCS*` access and broadcast extension access (`crates/coco-core/src/cart/multipak.rs`, lines 141–172).*

`HALT*` and pending NMI are wire-ORed across all slots. Every device is ticked
even while unselected, and every cartridge sound output is summed. A disk
controller keeps transferring a sector while software selects a clock in
another slot. By contrast, stock MPI `CART*` follows only the
CTS field. Some physical units were modified to join all four `CART*` lines;
CoCoVM deliberately does not model that field modification.

Put the FD-502 from [Chapter 16, *Floppy Disks: The WD1773 and the FD-502*](ch16-floppy-disks.md) in slot 4. With the switch set to 4 at reset,
BASIC can read the controller ROM. The `tests/mpi.rs` boot test checks for
the Disk BASIC banner. Once a transfer begins, the controller can hold the CPU
or signal completion even if software selects another slot.

## A Closed Set of Open Behaviors

An emulator could store `Box<dyn Cartridge>` and let every pak supply a trait
implementation. That is attractive dispatch, but a trait object has no
automatic serializable shape. CoCoVM saves the entire machine, including the
active cartridge's latches, interrupt state, and nested MPI slots. It therefore
stores a `Cart` enum whose variants enumerate the supported hardware.

![The `Cart` enum gives each supported cartridge a serializable variant while `Custom` remains a test-only escape hatch.](images/fig-17-03-cart-enum.svg)
*Figure 17-3. The `Cart` enum gives each supported cartridge a serializable variant while `Custom` remains a test-only escape hatch.*

```rust,ignore
#[non_exhaustive]
#[derive(Serialize, Deserialize)]
pub enum Cart {
    /// Nothing in the port ([`EmptySlot`]).
    Empty(EmptySlot),
    /// Plain (up to 32K) game/utility ROM pak.
    ROMPak(ROMPak),
    /// RoboCop/Predator-style banked ROM pak.
    BankedROMPak(BankedROMPak),
    /// Games Master Cartridge: banked ROM + SN76489A PSG.
    GamesMasterCartridge(GamesMasterCartridge),
    /// FD-502 floppy disk controller. Boxed for size, like [`Cart::SoundSpeechCartridge`].
    DiskCart(Box<crate::fdc::DiskCart>),
    /// Multi-Pak Interface. Boxed to break the size recursion — a
    /// [`MultiPak`] holds four [`Cart`] slots of its own.
    MultiPak(Box<MultiPak>),
    /// Orchestra-90/CC stereo DAC cartridge.
    Orch90(crate::orch90::Orch90),
    /// Disto real-time clock.
    DistoRTC(crate::rtc::DistoRTC),
    /// Deluxe RS-232 Program Pak.
    DeluxeRS232(crate::rs232::DeluxeRS232),
    /// Sound/Speech Cartridge. Boxed for size: the AY + speech-engine state
    /// is by far the largest cartridge (clippy `large_enum_variant`).
    SoundSpeechCartridge(Box<crate::ssc::SoundSpeechCartridge>),
    /// CoCo Max Hi-Res Input Module: a mouse/joystick pak with its own ADC,
    /// CoCo 1/2 only.
    CoCoMaxModule(CoCoMaxModule),
    /// Out-of-crate [`Cartridge`] implementation (test doubles) — see the
    /// type-level doc. Skipped: a boxed trait object has no serializable
    /// shape, so serializing a machine with one inserted is a hard error
    /// (`serde`'s generated `Err` for a skipped variant, not a panic) —
    /// documented intent, since only
    /// integration-test rigs can ever hit this variant.
    #[serde(skip)]
    Custom(Box<dyn Cartridge>),
}
```
*Listing 17-4. The serializable cartridge sum type (`crates/coco-core/src/cart/cart_enum.rs`, lines 25–61).*

Each public method on `Cart` matches the variant and calls the corresponding
trait method on its concrete payload. Dispatch is static for production
devices. `DiskCart`, `MultiPak`, and the Sound/Speech Cartridge are boxed to
control enum size or, for the MPI, to break recursive size: an MPI contains
four `Cart` values, one of which can itself be the `MultiPak` variant. Restore
validation rejects an MPI nested inside an MPI because real units cannot be
nested and the traversal intentionally descends only one level.

`Custom` preserves the useful open edge of the trait. Integration tests can
insert a recording cartridge that asserts `HALT*`, emits NMI, or remembers which
address it saw. Since an arbitrary external trait object cannot be serialized,
a snapshot containing `Custom` returns a specific error. Production stays a
closed, serializable data model; tests retain an extensible probe.

You can see that choice in the frontend's accessors. Methods such as
`as_disk_cart` and `as_disto_rtc` are ordinary enum matches, followed by a
search through MPI slots when necessary. There is no runtime type-name string
or unchecked downcast.

## Identifying an Image Without Rejecting It

A raw cartridge file carries no title, hardware kind, or machine requirement.
CoCoVM compares its byte length and IEEE CRC32 with `KNOWN_CARTRIDGE_ROMS`, a
manifest adapted from XRoar and cross-checked with MAME compatibility data.
A match supplies the printed title, optional year, publisher and catalog
number, the appropriate plain, banked, or Games Master hardware, and the CoCo
family it needs.

```rust,ignore
pub fn identify_cartridge(bytes: &[u8]) -> Option<&'static KnownCartridgeROM> {
    identify_cartridge_fingerprint(bytes.len(), crc32(bytes))
}

fn identify_cartridge_fingerprint(size: usize, crc32: u32) -> Option<&'static KnownCartridgeROM> {
    KNOWN_CARTRIDGE_ROMS
        .iter()
        .find(|rom| rom.size == size && rom.crc32 == crc32)
}
```
*Listing 17-5. Identifying a cartridge by size and CRC32 (`crates/coco-core/src/rom_db.rs`, lines 287–295).*

The size check belongs beside the checksum. It distinguishes images even in
the unlikely event of a CRC collision across different lengths and prevents a
matching prefix or padded file from borrowing trusted metadata.

Identification is advisory. Unknown and modified homebrew images remain
legitimate, so the New Machine dialog falls back to a plain ROM pak rather than
refusing to boot. Recognition improves the default hardware choice and the
label shown to the user; it is not copy protection or an allowlist.

TODO(screenshot): Capture the New Machine dialog after choosing a recognized cartridge ROM, showing its detected title and cartridge type; crop to the dialog as Figure 17-4.

*Figure 17-4. The manager identifies a cartridge from its ROM image.*

## Five More Kinds of Pak

Try the same routing rules on five more devices. For each one, ask which
addresses it decodes and which signals still reach the computer after you
move the switch.

### Disto Real-Time Clock

The Disto 4-N-1 clock presents an OKI MSM6242 through `$FF50`–`$FF53`.
`$FF50` is the data register, while writes to the next three addresses select
a clock register. The real card also uses two of those addresses for a printer
strobe; CoCoVM does not model that printer circuit. The core never reads the
host clock directly. The frontend injects a time-source closure, and the chip
keeps a signed offset so guest writes remain effective across pauses and
double-speed execution. [Chapter 19, *Printers, Serial Ports, and the Clock*](ch19-printers-serial-ports-and-the-clock.md)
returns to the MSM6242 register model.

### Deluxe RS-232 Program Pak

The Deluxe RS-232 Pak combines a 6551 ACIA at `$FF68`–`$FF6B` with an optional
4K EPROM. Its I/O addresses illustrate the MPI broadcast rule: the ACIA
decodes the raw address bus beyond `SCS*`, so it remains reachable in any slot.
Its interrupt output drives `CART*` as a level rather than tying `CART*` to Q. A
host endpoint supplies TCP, pseudo-terminal, or loopback bytes, while the ACIA
still determines guest-visible framing and timing. [Chapter 19](ch19-printers-serial-ports-and-the-clock.md) develops that
serial path.

### Orchestra-90/CC

Orchestra-90 has an 8K program ROM and two write-only eight-bit DAC latches:
left at `$FF7A`, right at `$FF7B`. It has no timer or interrupt for sample
pacing; the MC6809E program's delay loops are the clock. The pak ties `CART*` to
Q for autostart. Its held left and right values enter the MPI's shared analog
sum even when another slot owns `SCS*` or `CTS*`. Follow the samples from those latches to the host device in [Chapter 13, *Making Noise: The DAC, the Beeper, and the Audio Pipeline*](ch13-making-noise.md).

### Sound/Speech Cartridge

The Sound/Speech Cartridge is a computer inside the computer: a TMS7040
microcontroller runs its firmware, feeds an AY-3-8913 sound generator and an
SP0256-AL2 speech chip, and shares 2K of RAM. The CoCo sees a byte protocol at
`$FF7D` and `$FF7E`, another raw-address decode that the MPI broadcasts. This
large payload is boxed in `Cart`, but its serializable chip and protocol state
still participates in snapshots. [Chapter 14](ch14-sound-chips-and-synthetic-speech.md) follows the firmware handshake
and the two sound engines.

### CoCo Max Hi-Res Input Module

The CoCo Max module is neither a ROM nor a joystick-port adapter. It decodes an
eight-channel ADC window at `$FF90`–`$FF97` on the CoCo 1 and 2 bus. Channels
0 and 1 carry Y and X; channels 2 and 3 carry active-low buttons. A read returns
the previous conversion, then starts the selected conversion, so software must
respect the one-read pipeline. The CoCo 3 GIME owns this address range and
makes the module unavailable there. Compare its read sequence with the joystick circuit in
[Chapter 9, *The PIAs: Keyboard, Joysticks, and the Lines Between*](ch09-the-pias.md).

## Verification at the Boundaries

Cartridge tests are most valuable where two models meet. `tests/cart.rs`
checks constructor errors, mirror fill, the 32K half swap, Q-tied autostart,
and the cold-start route used by Disk BASIC. The autostart test places a small
marker program in a synthetic image and observes that it ran; its companion
leaves `CART*` idle and verifies that normal BASIC remains in control.

`tests/mpi.rs` gives each slot a recording `Custom` cartridge. It checks
`$FF7F` readback, full-byte writes, switch blocking and reset, independent SCS
and CTS selection, broadcast extension addresses, selected `CART*`, and shared
`HALT*`, `NMI*`, and ticking. Its ROM-backed integration test puts an FD-502 in
slot 4 and waits for the Disk BASIC banner, covering the chain from reset
switch value through MPI CTS routing to real firmware.

The specialized suites then exercise behavior behind the common boundary.
`tests/gmc.rs` checks bank selection and sound generation;
`tests/cocomax.rs` checks the pipelined ADC and the CoCo 3 exclusion;
`tests/vhd_boot.rs` boots a virtual hard disk while its controller ROM and the
FD-502 share an MPI. The ROM database tests verify unique fingerprints,
hardware assignments, machine tags, known matches, wrong sizes, and unknown
content.

Some of those boot tests need copyrighted ROM assets and skip when the local
asset directory is absent. The deterministic unit tests do not. This division
keeps the bus rules continuously testable without committing ROM bytes, while
allowing a suitably equipped checkout to verify the whole firmware path.

## One Port, Many Machines

The cartridge connector turns a small home computer into a host for other
machines. Sometimes the guest is only a mirrored ROM. Sometimes it owns a
UART, a clock, a sound processor, a microcontroller, or four more guests. The
common bus hooks let each device state only what it drives, while `Cart` gives
the running machine a concrete shape that can be saved and restored.

The two recurring rules are now visible. Address decoding is about wires, not
about convenient software ranges: the MPI switches `SCS*`, `CTS*`, and `CART*`, but
broadcasts devices that decode the raw bus. Image layout is also about wires:
the 32K half swap exists because file order and the GIME's external mapping do
not share a flat origin. Once those boundaries are explicit, the apparent
magic of an autostarting pak becomes ordinary routing, state, and edges.

The Becker port at `$FF41` shares an address with the Games Master
Cartridge. In [Chapter 18, *Hard Disks and DriveWire*](ch18-hard-disks-and-drivewire.md), you can follow a sector
through that port and compare the transfer with a virtual hard disk at `$FF80`.
