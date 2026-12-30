# Appendix A. CoCo I/O Register Reference

A read of `$FF41` can tell you that DriveWire has a byte waiting. A write to
the same address can select a disk drive, change a tone, or disappear.
To follow a bus trace, start with the machine model, then check which
device gets the access. The tables describe CPU reads, including their
side effects. To inspect a register without acknowledging an interrupt or
taking a byte out of a queue, use the debugger's `peek` operation ([Chapter 23, *The Debugger*](ch23-the-debugger.md)).

The map follows `bus/regs.rs`, `bus/io.rs`, and `bus/sam_path.rs` under
`crates/coco-core/src/` at `c0d4ca7`. *Open bus* reads as `$FF` in CoCoVM.
An unmapped write has no effect. The CoCo 3 tables assume the usual
`io_enabled` setting. With it off, `$FF00`–`$FFDF` follows the memory map,
and writes reach underlying RAM. See [Chapter 7, *The Address Space: SAM and the GIME MMU*](ch07-the-address-space.md).

To trace a register past the bus, start with `pia.rs` for the ports,
`gime.rs` for the CoCo 3, and `sam.rs` for the earlier machines.
Cartridge routing lives in `cart/multipak.rs`. The storage handlers are
in `fdc/disk_cart.rs` and `vhd.rs`. The serial, clock, speech and stereo
ports are in `rs232.rs`, `rtc.rs`, `ssc.rs` and `orch90.rs`.

Try the keyboard example in the [Preface](preface.md). If you see
a read of `$FF00`, check bit 2 of the last write to `$FF01` before
you interpret the result.

## $FF00–$FF3F · Peripheral Interface Adapters

All three models decode only the low two address bits within each PIA's
window. Add any multiple of four through `$1C` to a listed address to get
another name for the same register. For example, `$FF3E` and `$FF22` both
reach PIA1 side B. See [Chapter 9, *The PIAs: Keyboard, Joysticks, and the Lines Between*](ch09-the-pias.md).

| Address | Device | Port data and control lines | Chapter |
| --- | --- | --- | --- |
| `$FF00` | PIA0 A | Read active-low keyboard rows 6–0, with buttons on 3–0, and joystick comparator on 7. Writes load the output latch. | [9](ch09-the-pias.md) |
| `$FF01` | PIA0 CRA | CA1 senses horizontal sync. CA2 selects X (0) or Y (1) and sound source bit 0. | [9](ch09-the-pias.md) |
| `$FF02` | PIA0 B | Drive a column low to scan it. Read back the output latch on output pins and the input level on the others. | [9](ch09-the-pias.md) |
| `$FF03` | PIA0 CRB | CB1 senses field sync. CB2 selects right (0) or left (1) and sound source bit 1. | [9](ch09-the-pias.md) |
| `$FF20` | PIA1 A | Read cassette input on 0. Write serial output on 1 and the DAC on 7–2. | [9](ch09-the-pias.md), [13](ch13-making-noise.md), [15](ch15-cassettes.md), [19](ch19-printers-serial-ports-and-the-clock.md) |
| `$FF21` | PIA1 CRA | CA2 operates the cassette motor relay. | [15](ch15-cassettes.md) |
| `$FF22` | PIA1 B | Read printer BUSY on 0 and RAM size on 2. Write beeper on 1, color set on 3, GM0–GM2 on 4–6 and graphics select on 7. | [9](ch09-the-pias.md), [10](ch10-the-mc6847-vdg.md), [13](ch13-making-noise.md), [19](ch19-printers-serial-ports-and-the-clock.md) |
| `$FF23` | PIA1 CRB | CB1 senses `CART*`. CB2 enables the sound multiplexer. | [9](ch09-the-pias.md), [13](ch13-making-noise.md) |

**Port selection.** Bit 2 of CRA or CRB selects what the corresponding
port address reads and writes. Clear it for the data direction register
(1 for output, 0 for input on each pin). Set it for data. A data write
loads all eight latch bits. A data read combines output bits with live
inputs and clears both interrupt flags on that side. Reading the direction
or control register leaves the flags alone.

**Control bytes.** Bits 7 and 6 report the C1 and C2 flags. Writes replace
bits 5–0. Bits 5–3 control C2, with `%110` driving low and `%111` high.
CoCoVM uses bit 3 for the level and omits handshake, pulse and C2 interrupt
input behavior. Bit 1 selects the C1 edge (1 rising), and bit 0 enables its
interrupt. PIA0 drives IRQ and PIA1 drives FIRQ.

On a CoCo 1 or CoCo 2, the RAM probe at `$FF22` bit 2 reads low below
16K, high from 16K up to but excluding 32K, and follows PIA0 PB6 from
32K up. On a CoCo 3 it floats high.
For the connections that share these pins, see [Chapter 10, *The MC6847 VDG: Text, Semigraphics, and PMODE*](ch10-the-mc6847-vdg.md), [Chapter 13, *Making Noise: The DAC, the Beeper, and the Audio Pipeline*](ch13-making-noise.md), [Chapter 15, *Cassettes*](ch15-cassettes.md), and [Chapter 19, *Printers, Serial Ports, and the Clock*](ch19-printers-serial-ports-and-the-clock.md).

The sound source follows CB2 and CA2 on PIA0. In that order, `%00`
selects the DAC, `%01` the cassette, `%10` the cartridge and `%11` ground.
The beeper bypasses this switch. See [Chapter 13](ch13-making-noise.md).

## $FF40–$FF5F · Cartridge Select

Unclaimed cartridge addresses read as `$FF` and ignore writes.
Check `$FF90` bit 2 on a CoCo 3. With MC2 clear, every read
in this window returns `$00` and every write disappears. The CoCo 1 and
CoCo 2 always pass the access through. On all three, an enabled Becker
port takes `$FF41` and `$FF42` before the cartridge sees them. A Multi-Pak
routes the remaining accesses to the SCS-selected slot. See [Chapter 17, *Cartridges and the Multi-Pak Interface*](ch17-cartridges-and-the-multi-pak.md).

| Address | Device | Read | Write | Chapter |
| --- | --- | --- | --- | --- |
| `$FF40` | Banked ROM Pak or Games Master | `$FF` | Bits 2–0 choose a 16K bank. | [17](ch17-cartridges-and-the-multi-pak.md) |
| `$FF40`–`$FF47` | FD-502 DSKREG mirrors | `$FF` | Replace the drive control latch. | [16](ch16-floppy-disks.md) |
| `$FF41` | Games Master SN76489A | `$FF` | Latch a register or send more data to it. | [14](ch14-sound-chips-and-synthetic-speech.md) |
| `$FF41` | Becker status | `$02` if a reply byte is ready, otherwise `$00`. | Ignore, even with a disk controller installed. | [18](ch18-hard-disks-and-drivewire.md) |
| `$FF42` | Becker data | Remove one reply byte, or return `$00` if empty. | Send one request byte. | [18](ch18-hard-disks-and-drivewire.md) |
| `$FF48` | WD1773 | Return status and clear INTRQ. | Issue a command. | [16](ch16-floppy-disks.md) |
| `$FF49` | Track | Track register | Load track number. | [16](ch16-floppy-disks.md) |
| `$FF4A` | Sector | Sector register | Load sector number. | [16](ch16-floppy-disks.md) |
| `$FF4B` | Data | Take a byte and clear DRQ. | Supply a byte and clear DRQ. | [16](ch16-floppy-disks.md) |
| `$FF4C`–`$FF4F` | Unclaimed | `$FF` | Ignore. | [17](ch17-cartridges-and-the-multi-pak.md) |
| `$FF50` | Disto clock | Selected register, bits 3–0 | Write the low nibble. | [19](ch19-printers-serial-ports-and-the-clock.md) |
| `$FF51` | Clock address | `$FF` | Select register with bits 3–0. | [19](ch19-printers-serial-ports-and-the-clock.md) |
| `$FF52`–`$FF53` | Alternate clock addresses | `$00` (printer ready) | Same selection as `$FF51`. | [19](ch19-printers-serial-ports-and-the-clock.md) |
| `$FF54`–`$FF5F` | Unclaimed | `$FF` | Ignore. | [17](ch17-cartridges-and-the-multi-pak.md) |

**Disk controller.** DSKREG bit 7 enables HALT while DRQ is low. Bit 6
selects side 1 on drives 0–2, or drive 3 when bits 2–0 are clear.
Bit 5 gates NMI from INTRQ. CoCoVM omits FM/MFM encoding and stores
bit 4 without applying write precompensation. Bit 3 starts the motors.
Bits 2, 1 and 0 select drives 2, 1 and 0 in descending priority. INTRQ clears HALT enable.
With Becker enabled, you can still write DSKREG at `$FF43`. See [Chapter 16, *Floppy Disks: The WD1773 and the FD-502*](ch16-floppy-disks.md).

At `$FF48`, the high nibble selects restore (`$0`), seek (`$1`), step
(`$2`–`$3`), step in (`$4`–`$5`), step out (`$6`–`$7`), read sector
(`$8`–`$9`), write sector (`$A`–`$B`), read address (`$C`), force
interrupt (`$D`), read track (`$E`) or write track (`$F`).
Status bits 7–0 are not ready, write protect, unused, record not found,
CRC error, lost data, DRQ and busy. After a Type I command, bit 2 means
track zero and bit 1 stays clear.

**Games Master.** At `$FF41`, set bit 7 to select a register with bits
6–4 and supply its low nibble with bits 3–0. Even registers 0, 2 and 4
hold tone periods, register 6 controls noise and odd registers set
attenuation. Clear bit 7 to continue the selected register. A tone takes
its high six bits from this second byte. See [Chapter 14, *Sound Chips and Synthetic Speech*](ch14-sound-chips-and-synthetic-speech.md) and [Chapter 18, *Hard Disks and DriveWire*](ch18-hard-disks-and-drivewire.md).

**Clock.** The MSM6242 uses indices `$0`–`$B` for units and tens of
seconds, minutes, hours, day, month and year, in that order. In 12-hour
mode the hour tens digit includes PM in bit 2. Index `$C` reads the
derived weekday and ignores writes. At `$D`, bit 0 holds the reading and
bit 3 rounds to the nearest minute. Index `$E` stores a nibble. At `$F`,
bit 1 stops the clock and bit 2 selects 24-hour display when RESET (bit 0)
falls from 1 to 0.

## $FF60–$FF7F · Cartridge Extension and Multi-Pak

The extension through `$FF7E` bypasses MC2. A Multi-Pak sends writes to
all slots and stops reading at the first result other than `$FF`. The
addresses below assume the named device is present. An unclaimed port
returns `$FF` and ignores writes.

| Address | Device | Read | Write | Chapter |
| --- | --- | --- | --- | --- |
| `$FF60`–`$FF67` | Unclaimed | `$FF` | Ignore. | [17](ch17-cartridges-and-the-multi-pak.md) |
| `$FF68` | RS-232 Pak, 6551 data | Receive byte. Clear receive-full and error bits 3–0. | Load transmit byte. | [19](ch19-printers-serial-ports-and-the-clock.md) |
| `$FF69` | Status | Return flags and acknowledge IRQ. | Programmed reset with any byte. | [19](ch19-printers-serial-ports-and-the-clock.md) |
| `$FF6A` | Command | Command byte | 7–5 parity, 4 echo, 3–2 transmitter control, 1 disable receive IRQ, 0 DTR. | [19](ch19-printers-serial-ports-and-the-clock.md) |
| `$FF6B` | Control | Control byte | 7 stop bits, 6–5 word length, 4 receive clock, 3–0 baud selector. | [19](ch19-printers-serial-ports-and-the-clock.md) |
| `$FF6C`–`$FF79` | Unclaimed | `$FF` | Ignore. | [17](ch17-cartridges-and-the-multi-pak.md) |
| `$FF7A` | Orchestra-90/CC | `$FF` | Latch an eight-bit left sample. | [13](ch13-making-noise.md) |
| `$FF7B` | Orchestra-90/CC | `$FF` | Latch an eight-bit right sample. | [13](ch13-making-noise.md) |
| `$FF7C` | Unclaimed | `$FF` | Ignore. | [17](ch17-cartridges-and-the-multi-pak.md) |
| `$FF7D` | Sound/Speech reset | `$FF` | Bit 0 high resets the SP0256. A falling edge resets the controller and AY and clears busy. | [14](ch14-sound-chips-and-synthetic-speech.md) |
| `$FF7E` | Sound/Speech data | 7 command ready, 6 speech ready, 5 quiet, 4–0 all ones. | Latch a byte, assert INT3 and set busy. A second write replaces the pending byte. | [14](ch14-sound-chips-and-synthetic-speech.md) |
| `$FF7F` | Multi-Pak, CoCo 3 | Selector with bits in `$CC` forced high | Replace the selector and block the panel switch until reset. | [17](ch17-cartridges-and-the-multi-pak.md) |

The 6551 status bits from 7 to 0 are IRQ, DSR, DCD, transmit empty,
receive full, overrun, framing error and parity error. CoCoVM's byte
transport leaves the last two clear. Reading status acknowledges the
interrupt. Reading data consumes the byte.

Without a Multi-Pak, `$FF7F` reads `$FF` and ignores writes.
With one installed on a CoCo 3, bits 5–4 select the ROM and CART line.
Bits 1–0 select SCS. Each field counts from zero for slot 1. For example, writing `$30`
selects ROM from slot 4 and I/O from slot 1. Readback is `$FC`.
The CoCo 1 and CoCo 2 leave `$FF7F` open and drop writes.

## $FF80–$FF8F · Virtual Hard Disk

Only the CoCo 3 decodes these registers. On a CoCo 1 or CoCo 2 the
whole range reads `$FF` and ignores writes. On a CoCo 3 select the drive
first. Each drive keeps its own logical record number (LRN), buffer
address and status. See [Chapter 18](ch18-hard-disks-and-drivewire.md).

| Address | Read | Write | Chapter |
| --- | --- | --- | --- |
| `$FF80`–`$FF82` | `$00` | LRN bits 23–16, 15–8, 7–0, high byte first. | [18](ch18-hard-disks-and-drivewire.md) |
| `$FF83` | Last status | Execute `$00` read, `$01` write or `$02` flush. | [18](ch18-hard-disks-and-drivewire.md) |
| `$FF84`–`$FF85` | `$00` | Logical buffer address, high byte then low byte. | [18](ch18-hard-disks-and-drivewire.md) |
| `$FF86` | `$FF` | Select drive 0 or 1. Any other byte deselects both. | [18](ch18-hard-disks-and-drivewire.md) |
| `$FF87`–`$FF8F` | `$FF` | Unmapped. Ignore writes. | [7](ch07-the-address-space.md) |

With both drives deselected, `$FF80`–`$FF85` read `$FF` and ignore
writes. A sector command transfers 256 bytes through the CPU map before
the write to `$FF83` returns. Status is `$00` for success, `$02` for no
image, `$05` for an I/O error, `$FE` for an unknown command and `$FF`
at power-on or insertion.

## $FF90–$FFBF · CoCo Max or GIME

On a CoCo 1 or CoCo 2, only the first eight addresses go to the
cartridge's upper I/O decoder. A CoCo Max Hi-Res Input Module returns
the **previous** conversion on every read. To sample X, read `$FF91`
twice and keep the second byte. A Multi-Pak uses the same broadcast rule
as the cartridge extension. See [Chapter 17](ch17-cartridges-and-the-multi-pak.md).

| CoCo 1 and 2 | Read | Write | Chapter |
| --- | --- | --- | --- |
| `$FF90`, `$FF91` | Return the latch, then sample Y or X respectively. | Ignore. | [17](ch17-cartridges-and-the-multi-pak.md) |
| `$FF92`, `$FF93` | Return the latch, then sample left or right button (`$00` down, `$FF` up). | Ignore. | [17](ch17-cartridges-and-the-multi-pak.md) |
| `$FF94`–`$FF97` | Return the latch and leave it alone. | Ignore. | [17](ch17-cartridges-and-the-multi-pak.md) |
| `$FF98`–`$FFBF` | Open bus | Ignore. | [7](ch07-the-address-space.md) |

Without the module the eight ports also read as open bus. On a CoCo 3,
the GIME owns the entire block, even in compatibility mode.

### $FF90–$FF97 · System Control

| CoCo 3 | Read | Write | Chapter |
| --- | --- | --- | --- |
| `$FF90` INIT0 | Stored byte | 7 compatibility mode, 6 MMU enable, 5 IRQ enable, 4 FIRQ enable, 3 constant page, 2 SCS enable, 1–0 ROM map. | [7](ch07-the-address-space.md), [8](ch08-keeping-time.md) |
| `$FF91` INIT1 | Stored byte | Bit 5 selects the fast timer clock, bit 0 selects MMU task 1. Clear for horizontal sync and task 0 respectively. | [7](ch07-the-address-space.md), [8](ch08-keeping-time.md) |
| `$FF92` IRQENR | Return and clear pending IRQ bits. | Enable individual IRQ sources. | [8](ch08-keeping-time.md) |
| `$FF93` FIRQENR | Return and clear pending FIRQ bits. | Enable individual FIRQ sources. | [8](ch08-keeping-time.md) |
| `$FF94` | `$00` | Bits 3–0 load timer bits 11–8 and restart the timer. | [8](ch08-keeping-time.md) |
| `$FF95` | `$00` | Load timer bits 7–0 and restart the timer. | [8](ch08-keeping-time.md) |
| `$FF96`–`$FF97` | `$00` | Reserved. Ignore writes. | [7](ch07-the-address-space.md) |

INIT0 MC3 pins `$FE00`–`$FEFF` to physical `$7FE00`–`$7FEFF`. With ROM
visible, MC1–MC0 values `%00` and `%01` split internal and cartridge ROM
at `$C000`, `%10` selects internal ROM throughout and `%11` selects the
cartridge. The last 32 bytes always come from internal ROM.

Both interrupt registers use the same six bits. From bit 5 down they
select timer, horizontal border, vertical border, serial, keyboard
and cartridge. CoCoVM leaves the serial source inactive. Clearing an enable also clears the corresponding pending flag.
Reading `$FF92` leaves any flags in `$FF93` pending.
A timer value of zero stops the count. A nonzero value counts two extra
ticks on each load. See [Chapter 8, *Keeping Time: Clocks, Scanlines, and Interrupts*](ch08-keeping-time.md).

### $FF98–$FFBF · Video and Memory

The eight video controls read as `$00`. CoCoVM stores the written bytes.
Use the fields below to decode a trace. See [Chapter 11, *The GIME: CoCo 3 Graphics*](ch11-the-gime.md).

| CoCo 3 | Write | Chapter |
| --- | --- | --- |
| `$FF98` VMODE | 7 graphics (clear for text), 5 alternate burst phase, 4 composite monochrome, 3 request 50 Hz, 2–0 lines per row. Configured timing sets the actual field rate. | [11](ch11-the-gime.md) |
| `$FF99` VRES | 6–5 active lines, 4–2 horizontal resolution, 1–0 color depth. In text, bit 0 adds attributes. | [11](ch11-the-gime.md) |
| `$FF9A` BORDER | Bits 5–0 give the border color directly. | [11](ch11-the-gime.md) |
| `$FF9B` VBANK | Bits 3–0 select a 512K physical video bank. | [11](ch11-the-gime.md) |
| `$FF9C` VSCROLL | Bits 3–0 select the first scanline within a row. | [11](ch11-the-gime.md) |
| `$FF9D`, `$FF9E` VOFFSET | High byte then low byte of the offset in eight-byte units within the video bank. | [11](ch11-the-gime.md) |
| `$FF9F` HOFFSET | Bit 7 selects a 256-byte pitch. Bits 6–0 shift the start in two-byte steps. | [11](ch11-the-gime.md) |

| CoCo 3 | Device | Read | Write | Chapter |
| --- | --- | --- | --- | --- |
| `$FFA0`–`$FFA7` | Task 0 MMU | Bits 5–0 | Store all eight block bits. | [7](ch07-the-address-space.md) |
| `$FFA8`–`$FFAF` | Task 1 MMU | Bits 5–0 | Store all eight block bits. | [7](ch07-the-address-space.md) |
| `$FFB0`–`$FFBF` | Palette 0–15 | Full byte | Store all eight bits. The display uses bits 5–0. | [11](ch11-the-gime.md) |

For `$FF98`, codes 0–7 give 1, 1, 2, 8, 9, 10 or 11 lines per row,
then a repeating first line. At `$FF99`, the four field heights are 192,
200, 210 and 225 lines. CoCoVM approximates the third setting's hardware
glitch with 210. Horizontal codes 0–7 give 16, 20, 32, 40, 64, 80, 128 or
160 bytes per graphics row. Text uses 32, 40, 32, 40, 64, 80, 64 or 80
columns. Graphics color codes 0–3 give 1, 2, 4 or 4 bits per pixel.

Within either task, the low three address bits select the 8K logical
slot. Slot 0 begins at `$0000` and slot 7 at `$E000`. For example, write
`$41` to `$FFAB` to map task 1's `$6000`–`$7FFF` to block `$41` on
expanded RAM. The register reads back `$01`. You can program either task
while the other is active.

## $FFC0–$FFDF · SAM Strobes

A write to the even address clears one bit. A write to its odd neighbor
sets it, whatever byte you send. Reads return `$FF` throughout. Within a
group the lowest pair controls bit 0. For example, `$FFC6` clears F0,
`$FFC7` sets F0, and `$FFC9` sets F1. See [Chapter 7](ch07-the-address-space.md) and [Chapter 10](ch10-the-mc6847-vdg.md).

| Address pairs | Bits | CoCo 1 and CoCo 2 | CoCo 3 | Chapter |
| --- | --- | --- | --- | --- |
| `$FFC0`–`$FFC5` | V0–V2 | Select video counter mode. | Select compatible graphics row timing. | [10](ch10-the-mc6847-vdg.md), [11](ch11-the-gime.md) |
| `$FFC6`–`$FFD3` | F0–F6 | Set display base in 512-byte steps. | Set the compatible display base in the same units. | [10](ch10-the-mc6847-vdg.md), [11](ch11-the-gime.md) |
| `$FFD4`–`$FFD5` | P1 | With M1 set and TY clear, map the upper 32K of RAM into the low half when P1 is set. | Ignore. | [7](ch07-the-address-space.md) |
| `$FFD6`–`$FFD7` | R0 | Select fast CPU timing. CoCoVM applies it at every address. | Ignore. | [8](ch08-keeping-time.md) |
| `$FFD8`–`$FFD9` | R1 | Either R0 or R1 gives double speed. | R1 alone selects double speed. | [8](ch08-keeping-time.md) |
| `$FFDA`–`$FFDB` | M0 | Select the video address mask with M1. | Ignore. | [7](ch07-the-address-space.md) |
| `$FFDC`–`$FFDD` | M1 | Enable 64K mapping and the full video address. | Ignore. | [7](ch07-the-address-space.md) |
| `$FFDE`–`$FFDF` | TY | Clear for ROM, set for RAM through `$FEFF` when M1 is set. | Clear for ROM, set for RAM under the overlay. | [7](ch07-the-address-space.md) |

On the discrete SAM, M1–M0 values `%00`, `%01`, `%10`, `%11` mask video
addresses with `$0FFF`, `$3FFF`, `$FFFF`, `$FFFF`, respectively. CoCoVM
uses M1 alone for the CPU's memory-size decision. It also approximates
the address-dependent R0 speed switch. On the CoCo 3 the GIME records
V and F even while native video is active.

## $FFE0–$FFFF · Internal ROM and Vectors

Every model drops writes here, even with TY set. The CoCo 1 and CoCo 2
read a mirror of Color BASIC at `$BFE0`–`$BFFF`. The CoCo 3 reads the last
32 bytes of internal ROM regardless of the MMU and cartridge selection.
The CPU fetches the high byte of each vector first. See [Chapter 4, *The MC6809 Programmer's Model*](ch04-the-mc6809-programmers-model.md) and [Chapter 7](ch07-the-address-space.md).

| Address | Read | Chapter |
| --- | --- | --- |
| `$FFE0`–`$FFF1` | Internal ROM preceding the vectors | [7](ch07-the-address-space.md) |
| `$FFF2`–`$FFF3` | SWI3 | [4](ch04-the-mc6809-programmers-model.md) |
| `$FFF4`–`$FFF5` | SWI2 | [4](ch04-the-mc6809-programmers-model.md) |
| `$FFF6`–`$FFF7` | FIRQ | [4](ch04-the-mc6809-programmers-model.md), [8](ch08-keeping-time.md) |
| `$FFF8`–`$FFF9` | IRQ | [4](ch04-the-mc6809-programmers-model.md), [8](ch08-keeping-time.md) |
| `$FFFA`–`$FFFB` | SWI | [4](ch04-the-mc6809-programmers-model.md) |
| `$FFFC`–`$FFFD` | NMI | [4](ch04-the-mc6809-programmers-model.md) |
| `$FFFE`–`$FFFF` | Reset | [4](ch04-the-mc6809-programmers-model.md) |
