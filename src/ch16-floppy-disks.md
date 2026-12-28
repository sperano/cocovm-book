# Floppy Disks: The WD1773 and the FD-502

Type `DIR` under Disk Extended Color BASIC and the drive light comes on. A moment later, the screen fills with names. Between those two visible events, an 0.9 MHz processor accepts 256 bytes arriving at a pace set by a spinning disk. It cannot ask the disk to wait while it finishes another instruction.

The FD-502 solves that problem with a surprisingly direct bargain: when the controller has no byte ready, it stops the MC6809E. When the byte arrives, it releases the processor long enough to execute the load that takes it. At the end of the sector it raises NMI to leave the transfer loop. Timing is part of the interface, not an implementation detail.

This chapter follows that bargain from Disk BASIC's register writes through CoCoVM's WD1773 state machine. Along the way, we will read JVC disk geometry, see why a headerless OS-9 image needs a second opinion, and turn a Write Track byte stream into sectors. By the end, you can trace a sector read from command to NMI and identify which parts of the model are functional approximations rather than measured hardware timing.

## A Cartridge That Adds a Disk System

The FD-502 places a DOS ROM and a WD1773 floppy disk controller in a cartridge. It is not an autostart cartridge. During cold start, BASIC looks at `$C000` for the `DK` signature and, when it finds one, enters Disk Extended Color BASIC. This is why adding a disk controller to a running machine requires a power cycle: the probe belongs to cold start.

The cartridge responds in two address windows. Its ROM appears through the cartridge ROM window, while the controller uses the SCS I/O window at `$FF40` through `$FF4B`. The first eight addresses are mirrors of a write-only board latch called DSKREG. The last four are the WD1773 registers.

| Address | Write | Read |
| --- | --- | --- |
| `$FF40`–`$FF47` | DSKREG, mirrored | Open bus |
| `$FF48` | WD1773 command | WD1773 status; clears INTRQ |
| `$FF49` | Track register | Track register |
| `$FF4A` | Sector register | Sector register |
| `$FF4B` | Data register; clears DRQ | Data register; clears DRQ |

The split matters. The WD1773 knows about tracks, sectors, bytes, DRQ, and INTRQ. It does not know which of four CoCo drives is selected, which side the cable selects, or how its lines reach HALT* and NMI. DSKREG and the FD-502 board supply that glue. CoCoVM preserves the division: `WD1773` owns the command state machine, while `DiskCart` owns DSKREG, the DOS ROM, and four optional `JVCDisk` images.

![The FD-502 maps a mirrored DSKREG latch and four WD1773 registers into the SCS window.](images/fig-16-01-fd502-registers.svg)
*Figure 16-1. The FD-502 maps a mirrored DSKREG latch and four WD1773 registers into the SCS window.*

## DSKREG: One Byte of Board Wiring

Every DSKREG bit controls wiring outside the WD1773.

| Bit | Mask | Meaning in CoCoVM |
| ---: | ---: | --- |
| 7 | `$80` | Enable HALT* while DRQ is low |
| 6 | `$40` | Select side 1 for drives 0–2, or select drive 3 |
| 5 | `$20` | Select double density and enable NMI from INTRQ |
| 4 | `$10` | Write precompensation select; stored but not acted on |
| 3 | `$08` | Turn the motor on |
| 2 | `$04` | Select drive 2 |
| 1 | `$02` | Select drive 1 |
| 0 | `$01` | Select drive 0 |

Several traps fit into that small table. DSKREG is write-only; reading any of its mirrors returns the cartridge I/O open-bus value, not the last byte written. Bit 6 has two jobs. With no lower drive-select bit, it selects drive 3 and therefore means side 0. With drive 0, 1, or 2 selected, it chooses side 1.

Multiple drive bits do not select multiple drives. The priority is bit 2, then bit 1, then bit 0, then bit 6. Thus `%00000111` selects drive 2. CoCoVM implements this explicitly rather than treating the low bits as a binary number.

```rust,ignore
fn selected_drive(reg: u8) -> Option<usize> {
    if reg & dskreg::DRIVE2 != 0 {
        Some(2)
    } else if reg & dskreg::DRIVE1 != 0 {
        Some(1)
    } else if reg & dskreg::DRIVE0 != 0 {
        Some(0)
    } else if reg & dskreg::DRIVE3_OR_SIDE != 0 {
        Some(3)
    } else {
        None
    }
}
```
*Listing 16-1. DSKREG drive selection follows the board's priority, not binary decoding (crates/coco-core/src/fdc/disk_cart.rs, lines 36–50).*

Bit 5 also has a double life. The implementation passes it to the WD1773 as the density choice, and the cartridge uses it to gate INTRQ onto NMI. The real controller's DDEN pin is active in the opposite sense. CoCoVM does not emulate that electrical polarity because density affects only the Write Track parser: double-density MFM is parsed, while single-density FM is not. Bit 4 is retained in the latch but write precompensation has no modeled effect.

The motor bit contributes to status and to the frontend's drive light. A drive is active when it is selected and the shared motor bit is on. CoCoVM does not model motor spin-up, rotational position, index pulses, or mechanical head travel time. Those omissions are important when we reach timing: the model provides the delays that software currently needs, not a rotating-media simulation.

## Four Families of Commands

Writing `$FF48` dispatches a command by its high nibble. The low bits modify the command. Except for Force Interrupt, a command written while BUSY is set is ignored.

*Type I* commands position the head. Restore moves to track 0; Seek moves to the track number already placed in the data register; Step repeats the remembered direction; Step In and Step Out choose a new direction. A step can move the physical head without updating the visible track register. The optional verify bit checks whether the resulting physical track exists in the mounted image and sets record-not-found if it does not.

*Type II* commands read or write sectors. The ordinary form transfers one sector. The multiple-sector form advances the sector register and continues until the next sector does not exist, then reports record-not-found. A write to a protected image ends immediately with write-protect set and INTRQ high.

*Type III* covers Read Address, Read Track, and Write Track. Read Address returns six bytes: physical track, selected side, first sector ID, size code, and two zero CRC bytes. CRC calculation is not modeled. Read Track is unimplemented and completes as record-not-found. Write Track consumes 6,400 host bytes. In double density it recognizes the MFM formatting marks used by DSKINI; in single density it consumes and discards the FM stream.

*Type IV* is Force Interrupt. It cancels any operation, even while BUSY. When its I3 bit is set, it raises INTRQ immediately. That makes it both an abort mechanism and a compact way for tests to exercise the cartridge's interrupt wiring.

| Type | High nibble | Commands modeled | Principal result |
| --- | --- | --- | --- |
| I | `$0`–`$7` | Restore, Seek, Step, Step In, Step Out | Move the physical head; optionally update or verify track |
| II | `$8`–`$B` | Read Sector, Write Sector, single or multiple | Transfer sector data through DRQ |
| III | `$C`, `$E`, `$F` | Read Address, Read Track, Write Track | Return an ID, report RNF, or parse a format stream |
| IV | `$D` | Force Interrupt | Cancel BUSY; optionally raise INTRQ |

Command type also changes the meaning of status bits 1 and 2. After Type I, bit 1 is index pulse and bit 2 is TRACK0. After Type II or III, they are DRQ and lost data. CoCoVM leaves index pulse clear because Disk BASIC does not require it. The remaining implemented bits keep their meanings: BUSY at bit 0, CRC error at bit 3, record-not-found at bit 4, record type at bit 5, write protect at bit 6, and not ready at bit 7. CRC error and deleted-record type exist in the layout but are never produced by the current model.

Reading status clears INTRQ. Reading or writing data clears DRQ. These side effects are central to driver loops; a debugger that merely inspects `$FF48` or `$FF4B` through the live bus can change the operation it is observing.

## The Byte That Stops the Processor

A sector read begins with software selecting a drive, side, motor, density, and NMI policy in DSKREG. It writes the track and sector registers as needed, then sends Read Sector to `$FF48`. The controller clears DRQ because no byte is ready yet. When software sets DSKREG's HALT-enable bit, the cartridge asserts HALT* whenever DRQ is low:

```rust,ignore
fn update_lines(&mut self) {
    if self.fdc.intrq {
        self.dskreg &= !dskreg::HALT_ENABLE;
    }
    let nmi_line = self.fdc.intrq && self.dskreg & dskreg::DENSITY_AND_NMI_ENABLE != 0;
    if nmi_line && !self.nmi_line {
        self.nmi_pending = true;
    }
    self.nmi_line = nmi_line;
}

// ...

fn halt_asserted(&self) -> bool {
    !self.fdc.drq && self.dskreg & dskreg::HALT_ENABLE != 0
}
```
*Listing 16-2. `DiskCart` turns DRQ and INTRQ into the FD-502's HALT* and edge-latched NMI behavior (crates/coco-core/src/fdc/disk_cart.rs, lines 179–190 and 255–257).*

While HALT* is asserted, [Chapter 8, *Keeping Time*](ch08-keeping-time.md) showed that the MC6809E retires no instructions but the virtual machine continues to tick its cartridge. When the first byte becomes ready, WD1773 places it in the data register and raises DRQ. HALT* releases. The processor executes its waiting `LDA $FF4B`; that read takes the byte and clears DRQ, so HALT* asserts again. The same instruction can sit at the center of a 256-byte transfer without a polling branch around it.

![A Read Sector command alternates HALT* with DRQ windows, then raises INTRQ and NMI after the last byte.](images/fig-16-02-sector-read-timeline.svg)
*Figure 16-2. A Read Sector command alternates HALT* with DRQ windows, then raises INTRQ and NMI after the last byte.*

Completion has an ordering constraint. INTRQ clears HALT-enable and, when DSKREG bit 5 is set, produces a rising NMI edge. If INTRQ rose at the same instant as the final DRQ, the processor could accept NMI before its `LDA $FF4B` consumed the last byte. CoCoVM therefore lets the final byte out first, then delays completion by two byte times. The machine scheduler supplies the other half of the guarantee: the first instruction after HALT* releases runs before a pending interrupt is serviced.

This sequence fixes a real class of emulator bugs. A transfer may look correct when filled with zeroes even if the last byte disappears. The integration test loads a pattern with nonzero bytes at sector boundaries and requires `LOADM` to preserve every byte. The content choice turns an ordering failure into an exact mismatch.

## Functional Timing, with Load-Bearing Delays

CoCoVM describes its WD1773 as functional rather than cycle-exact. It does not reproduce command step rates, head settling, rotational latency, or the index pulse. Instead, `tick` advances deterministic operation states using four timing values.

| Event | CoCoVM delay | Purpose |
| --- | ---: | --- |
| Successive transfer bytes | 30 CPU cycles | Approximate a 32 µs double-density byte at 0.895 MHz |
| First sector or address byte | 900 cycles | Keep the first DRQ beyond driver setup code |
| Type I settle or not-found result | 64 cycles | Make BUSY observable for a deterministic interval |
| Final read byte to INTRQ | 60 cycles | Represent two CRC byte times and protect the last data load |

The 900-cycle first-byte latency is 30 modeled byte times. It stands for finding an ID address mark, reading its ID and CRC, passing Gap 2, and reaching the data mark. It is only a minimum; real media can require nearly another revolution. The important compatibility fact is that it exceeds NitrOS-9's `boot_1773` setup delay of about 54 CPU cycles. That driver issues the command, delays, then enables HALT and enters its data-register loop. A first DRQ after only 30 cycles arrives before the driver is ready, causing skipped bytes and a lost-data result.

Once transfer begins, each unread byte still matters. If another read byte arrives while DRQ remains high, the controller sets lost data and continues. Write transfers work differently: the controller raises DRQ and then waits indefinitely for the host to write `$FF4B`; there is no modeled write timeout.

Multiple-sector commands use 30 cycles before the next sector rather than repeating the 900-cycle first search. This is another functional choice. It keeps streaming deterministic, but it is not a claim about a real inter-sector gap.

> **Warning:** The constants above are compatibility timings in CoCoVM, not a timing table for physical WD1773 hardware. The code explicitly calls the 64-cycle settle delay non-hardware and does not model rotation.

## From a File to Tracks and Sides

CoCoVM keeps a mounted floppy as a JVC image in memory. The format is also commonly carried in a `.dsk` file. Its optional header is unusual: the header length is the entire file length modulo 256. A file whose length is an exact multiple of 256 has no header and uses defaults.

| Header byte | Field | Default when absent |
| ---: | --- | ---: |
| 0 | Sectors per track | 18 |
| 1 | Sides | 1 |
| 2 | Sector-size code, with size `128 << code` | 1, or 256 bytes |
| 3 | First sector ID | 1 |
| 4 | Per-sector attribute-byte flag | 0 |

CoCoVM rejects a nonzero attribute flag because that JVC variant adds a byte to every sector. It also rejects a geometry whose data length does not divide into complete tracks. A zero-byte new image is valid: it begins with zero tracks and grows when formatting lays down sectors.

Within the data portion, sectors are track-major and side-interleaved. For a two-sided image the order is track 0 side 0, track 0 side 1, track 1 side 0, track 1 side 1. Figure 16-3 shows the offset formula used by `sector_offset`.

![A JVC image has an optional short header followed by track-major, side-interleaved sector rows.](images/fig-16-03-jvc-layout.svg)
*Figure 16-3. A JVC image has an optional short header followed by track-major, side-interleaved sector rows.*

Headerless OS-9 images expose an ambiguity. A 40-track, two-sided image with 18 sectors per track has the same byte length as an 80-track, one-sided image. Plain JVC defaults choose the latter. CoCoVM therefore examines logical sector zero, LSN0, but only for a headerless image. It reads the 24-bit total-sector count at offset `$00`, the side flag at `$10`, and the 16-bit sectors-per-track value at `$11`.

The sniff is deliberately conservative. Sectors per track must equal the headerless JVC default of 18. The declared total multiplied by 256 must equal the file length. The total must divide evenly into complete track-and-side groups, and the resulting track count must fall between 1 and 82. Only then can LSN0 change the side count to two and halve the naive track count. An explicit JVC header always wins.

```rust,ignore
if dd_spt != DEFAULT_SECTORS_PER_TRACK {
    return None;
}
let headerless_sector_size = 128usize << DEFAULT_SECTOR_SIZE_CODE;
if dd_tot as usize * headerless_sector_size != file_len {
    return None;
}
let sectors_per_side_group = dd_spt * sides;
if !(dd_tot as usize).is_multiple_of(sectors_per_side_group) {
    return None;
}
let implied_tracks = dd_tot as usize / sectors_per_side_group;
if implied_tracks == 0 || implied_tracks > MAX_FORMAT_TRACKS {
    return None;
}
Some(sides)
```
*Listing 16-3. OS-9 geometry is accepted only when LSN0 agrees with the whole headerless image (crates/coco-core/src/fdc/jvc.rs, lines 57–72).*

## Formatting Is Parsing, Not Filling

Disk BASIC's DSKINI does not hand the controller a ready-made array of sectors. It issues Write Track and streams the bytes that would create gaps, synchronization runs, address marks, ID fields, data fields, and CRCs on magnetic media. An emulator backed by a sector image must recover the sector structure from that stream.

In double density, CoCoVM recognizes the WD1773's special host bytes. `$F5` represents an MFM A1 synchronization byte. `$FE` begins an ID address mark; the next four literal bytes are track, side, sector, and size code. `$FB` and `$F8` begin normal and deleted data fields. `$F7` asks the controller to write two CRC bytes and serves as the host-side field terminator. `$F6`, the index-mark preamble, is treated as filler because DSKINI does not emit an index address mark.

![The Write Track parser moves from gap to sync, records an ID field, gathers a data field, and commits it at the CRC marker.](images/fig-16-04-write-track-states.svg)
*Figure 16-4. The Write Track parser moves from gap to sync, records an ID field, gathers a data field, and commits it at the CRC marker.*

The parser is mark-triggered. It ignores arbitrary gap bytes until `$F5`, then interprets the next non-`$F5` byte as an address mark. A completed ID field is not enough; `$F7` must terminate it before the track, sector, and size become current. A data mark chooses a payload length from that last ID, falling back to the mounted image's sector size or 256 bytes. After the payload, another `$F7` commits the sector.

```rust,ignore
fn step_data_field_term(
    buf: Vec<u8>,
    val: u8,
    disk: Option<&mut JVCDisk>,
    hw_side: u8,
    last_id_field: Option<(u8, u8, u8)>,
) -> FormatState {
    if val == mfm::WRITE_CRC {
        if let (Some(d), Some((track, sector, size_code))) = (disk, last_id_field) {
            d.format_sector(track, hw_side, sector, size_code, &buf);
        }
        FormatState::Gap
    } else {
        FormatState::DataFieldTerm(buf)
    }
}
```
*Listing 16-4. A complete data field reaches the image only when its CRC marker arrives (crates/coco-core/src/wd1773/transfer.rs, lines 286–304).*

The ID field's side byte is discarded. The real WD1773 takes side selection from board wiring, so the parser uses the live DSKREG side when it writes the sector. This distinction also appears during Read Sector: the implementation samples the live side when the first data byte streams, not only when the command is dispatched. The OS-9 RBF driver changes DSKREG during that interval.

Formatting writes each sector as soon as its data field completes. It does not wait for all 6,400 Write Track bytes. If the sector's track is beyond the image, the image grows with zero-filled whole tracks, up to track 81. A side, sector ID, or size that disagrees with the image geometry is ignored because the physical controller has no file-format error channel. A protected image rejects Write Track before transfer begins.

The implementation does not calculate or validate CRCs, preserve raw gaps, reproduce weak sectors, model deleted-data status, or parse FM formatting. JVC is a sector image, so those magnetic details have nowhere to live. The model is sufficient for DSKINI's double-density stream and states its limits rather than pretending to be a flux-level drive.

## Dirty Media and Snapshots

Sector writes and completed format fields modify the in-memory image and set its dirty flag. The frontend writes a dirty floppy back to its original path before ejecting it, replacing it, removing the disk cartridge, saving state, suspending, stopping, or quitting. A failed write leaves the disk mounted and dirty so a later attempt can retry; an operation that would discard the only modified copy is aborted.

A snapshot separates device state from media content. It serializes the WD1773 registers, command state, timing countdown, and in-flight transfer buffer. It does not embed the DOS ROM or whole floppy image. Those media are recorded by path and SHA-256 hash, flushed before the snapshot is made, then supplied again during restore. Geometry is re-parsed and must match the geometry captured in the controller state.

The transfer buffer is the subtle exception. A Read Sector already in progress carries the staged sector bytes inside the snapshot because they are now device state, like RAM or a CPU register. The backing image itself remains external. Restore validates the buffer index and checks sector transfer bounds against the reattached disk before execution resumes.

This policy keeps copyrighted disk images out of `.ccstate` while preserving an exact mid-sector stop. It also means a snapshot is not a backup of removable media. Move or alter the referenced image and restoration can fail its media or geometry checks.

TODO(screenshot): Capture a running CoCoVM VM after `DIR` lists a mounted disk, with the status bar's selected drive icon lit; crop to the VM window as Figure 16-5.

## Verification from Registers to Operating Systems

The controller tests begin at the latch. They prove DSKREG reads as open bus, drive-selection priority, bit 6's side-versus-drive-3 behavior, HALT* as “HALT enabled and DRQ low,” INTRQ clearing HALT-enable, and NMI occurring once on the enabled rising edge. Status tests distinguish missing media and a stopped motor.

WD1773 tests then drive registers directly. Restore and Seek check physical and visible tracks. Sector reads require 256 exact bytes paced by DRQ, verify the 900-cycle first-byte delay, and change side selection between command dispatch and the data field. Writes round-trip through the image; write protection, missing sectors, multiple-sector rollover, Force Interrupt, and status-read side effects each reach their error or completion branch.

Geometry tests cover header defaults, explicit headers, the side-interleaved offset formula, invalid dimensions, unsupported attribute bytes, and the OS-9 LSN0 acceptance and rejection paths. The Write Track test sends a synthetic DSKINI-style stream and checks the resulting sectors, image growth, and dirty state.

The strongest checks boot software. With ROM assets present, one test reaches Disk BASIC and requires `DIR` to list a synthesized file. Another runs `LOADM` across sector boundaries and compares every nonzero byte. DSKINI formats a zero-track image and then runs `DIR` without an I/O error. A NitrOS-9 Level 2 disk boots to its shell prompt, exercising the delayed first DRQ and live side selection. The HDB-DOS integration test switches between DriveWire and the FD-502 and verifies both directories.

Snapshot tests stop a standalone FD-502, and another inside a Multi-Pak, with HALT* asserted in the middle of a sector. Original and restored machines must finish with identical bytes and CPU snapshots. Tests needing ROMs or the NitrOS-9 image return early when those external assets are absent, so their presence is required before treating those particular paths as executed.

The boundaries of that evidence are as useful as the passes. There is no cycle-exact rotational model, no index pulse, no Read Track, no FM format parser, and no generated CRC. The tests establish compatibility with the drivers and images they exercise, not every WD1773 board or damaged disk.

The FD-502 turns a floppy's pace into processor control. DSKREG selects the mechanism, DRQ opens brief windows for byte instructions, and INTRQ closes the operation with an NMI only after the last byte is safe. CoCoVM models that conversation at the level software observes while keeping disk geometry and formatting explicit. The next chapter follows the same cartridge port beyond the disk controller, where banked ROMs and the Multi-Pak make selection itself part of the machine.
