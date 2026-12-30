# Appendix E. Further Reading

A store to `$FFDF` can make BASIC disappear. Which address brings it
back? The comment on `SAM::ty` in `crates/coco-core/src/sam.rs` names
two books that disagree and gives you a third place to look.

The paths here refer to [CoCoVM](https://github.com/sperano/cocovm) at the
revision in the [Preface](preface.md). Manual citations follow the source
comments. Look for the edition that matches your machine in the
[Color Computer Archive](https://colorcomputerarchive.com/).

## The Color Computer family

The dates in [Chapter 1, *Meet the Color Computer*](ch01-meet-the-color-computer.md)
follow the U.S. product line. Two dates often turn up for its end. Dan
Knight dates Tandy's decision to drop the computer. F. G. Swygert follows
the machine through its last catalog appearance.

### Origins

The Centre for Computing History describes the joint project in Fort Worth
and Austin, the choice of a television for the display, the processor, and
the early memory configurations. Matthew Reed reconstructs the launch from
Radio Shack catalogs, including the two BASIC options, the disk interface,
and the announcement of the successor. See the Centre's
[TRS-80 Color Computer](https://www.computinghistory.org.uk/det/42148/TRS-80-Color-Computer/) and Reed's
[The TRS-80 Color Computer](https://www.trs-80.org/color-computer-1.html).

For the later board revisions, [CoCopedia's Color Computer 2](https://www.cocopedia.com/wiki/CoCo_2)
describes the two display generators and how to tell them apart.
The model number alone can leave the chip in doubt.

### Three generations

Dan Knight follows the terminal design into the home computer, compares the
CoCo 2 board with its predecessor, and describes the CoCo 3's RAM upgrades,
monitor connections, text modes, and operating systems. His account dates
the end of the product line to 1990. See
[CoCo: A Brief History of the TRS-80 Color Computer](https://lowendmac.com/2015/coco-a-brief-history-of-the-trs-80-color-computer/),
*Low End Mac*.

F. G. Swygert's catalog chronology identifies the last Tandy listing and the
last Tandy CoCo ad in *The Rainbow*. See PDF page 35 of the second edition of
[Tandy's Little Wonder, the Color Computer: 1980–1991](https://os9projects.com/CD_Archive/TUTORIAL/COCO/LITTLEWONDER/Cocobook-TLW2.pdf#page=35).

### Hardware and software

Chris Lomont connects the parts on the board to the addresses a program
uses. Start with the PIAs, VDG, SAM, and GIME on pages 7–10, then compare
the memory maps and BASIC command summaries. See
[Color Computer 1/2/3 Hardware Programming](https://www.lomont.org/software/misc/coco/Lomont_CoCoHardware.pdf), version 0.82.

For the NTSC CoCo 3 oscillator and the relationship between processor speed
and video, see the crystal comparison in the hardware section of
Rodger Alexander and Scott Honaker's
[OS-9 Level Two and the Tandy Color Computer-3](https://colorcomputerarchive.com/repo/Documents/Books/OS-9%20Level%20II%20and%20the%20Tandy%20Color%20Computer%203%20%281994%29%28Rodger%20Alexander%29.pdf#page=71).
Lomont gives the corresponding SAM divisors for the earlier machines.

## Manuals and data sheets

### The processor

Use the condition code tables in Motorola's MC6809 and MC6809E data
sheets to check the flags an instruction changes. For the first NMI after
reset, the comment on `nmi_armed` in `crates/mc6809/src/lib.rs` cites
§1.11.10.1 of Motorola's *MC6809–MC6809E Microprocessor Programming Manual*.
Try the interrupt once before loading S and once afterward.

Darren Atkinson's
[Motorola 6809 and Hitachi 6309 Programmer’s Reference](https://colorcomputerarchive.com/repo/Documents/Books/Motorola%206809%20and%20Hitachi%206309%20Programming%20Reference%20%28Darren%20Atkinson%29.pdf)
is the CPU core's `6x09_Instruction_Sets.pdf`. For gaps in the opcode map,
see the 6809 Decoder project's
[Undocumented 6809 Behaviours](https://github.com/hoglet67/6809Decoder/wiki/Undocumented-6809-Behaviours).
Compare [Flexemu's self-checking program](https://github.com/aladur/flexemu/blob/master/src/tools/cputest.txt)
proposed in `DESIGN.md` §5 with the tests in
[Chapter 6, *Trusting the CPU*](ch06-trusting-the-cpu.md).

### The board and the ROMs

Start with Tandy's *Color Computer 2 NTSC Service Manual* (26-3026/26-3027)
and *Color Computer 3 Service Manual*. For the SAM, `sam.rs` cites pages 8–10
of the first. Compare the entry for TY with Bob Russell's
[Color Computer Memory Map](https://colorcomputerarchive.com/repo/Documents/Books/Color%20Computer%20Memory%20Map%20%28Bob%20Russell%29.pdf)
and the appendix to *Color BASIC Unravelled*. The appendix reverses the
pair. On a 64K CoCo 2, a write to `$FFDF` selects all RAM and a write to
`$FFDE` restores the ROM map.

Compare Figure 4-10 in the CoCo 2 manual and Figure 5-9 in the CoCo 3
manual with page 15 of Tandy's *Introducing Your Color Computer 3*.
The matrix shows which keys share a wire. The layout comments in
`coco-egui` credit a photograph of a 64K CoCo 2 for the arrow positions.

Read Motorola's MC6821 (PIA), MC6883 (SAM), and MC6847 (VDG) data sheets
alongside the schematics. For the audio multiplexer, follow Tandy's service
manual table through MAME's `coco.cpp` (`update_sound`). For cassette blocks
see the §5.10 reference in `cassette.rs`.

Match the Western Digital WD1773 data sheet to the FD-502 wiring in MAME's
`coco_fdc.cpp`. For the Disto 4-N-1, read the OKI MSM6242 data sheet with
`clock2_disto4.asm` in NitrOS-9. For register reads see MAME's `msm6242.cpp`.
For the date arithmetic in `rtc.rs` see
[Howard Hinnant's calendar algorithms](https://howardhinnant.github.io/date_algorithms.html).

For the delay after the cassette motor starts, `cassette.rs` points to
`LA7D1` in *Color BASIC Unravelled*. For the CoCo 3, compare the tables in
*Super Extended BASIC Unravelled II* with John Kowalski's
[Sock's GIME register reference](https://www.6809.org.uk/twilight/sock/gime.html).
Read the comment on `LPF_LINES` in `crates/coco-core/src/gime.rs` to see
why CoCoVM draws 210 lines when the GIME can keep counting.

### Sound and printers

For the page 13 example in Tandy's *Speech/Sound Cartridge Owner's Manual*
(26-3144), follow the commands in Appendix A and the allophones in Appendix C
through `ssc/commands.rs` and `crates/coco-core/tests/ssc/speech.rs`.
For the TMS7040, `crates/tms7000` cites Texas Instruments' *TMS7000 Family
Data Manual* (SPND001B for timers and interrupts, SPND001C for memory maps).
For the SP0256, `sp0256/lpc.rs` traces the coefficient table through MAME
to the General Instrument SP0250 data sheet.

For character codes, `dmp_charset.rs` cites the *DMP-105 Operation Manual*,
Appendix C, and the *DMP-130 Operation Manual*, Table 26 and page 81.
For the DMP-130's Tandy and IBM commands see pages 27–77 and 89–99.
For a test you can make with a ruler, compare the graphics feed on pages
25 and 39 of the DMP-105 manual with Appendix D, page 51. They disagree.
`dmp105.rs` follows the command description.

## Emulator projects

CoCoVM's `README.md` recalls Jeff Vavasour's DOS emulators, Virtual CoCo
on the Mac, MESS (now part of MAME), and CoCoNut on Palm OS.

[VCC](https://github.com/VCCE/VCC) and
[OVCC](https://github.com/WallyZambotti/OVCC) concentrate on the CoCo 3.
[XRoar](https://www.6809.org.uk/xroar/) and [MAME](https://www.mamedev.org/)
cover all three generations. For the earlier display hardware, try
[Clock Signal](https://github.com/TomHarte/CLK) or open
[JS Mocha](https://www.haplessgenius.com/mocha/) in a browser.

Read §§2–4 of CoCoVM's `DESIGN.md` alongside `crates/coco-core/src/bus.rs` and
`crates/coco-core/src/machine/run.rs` to see which proposals reached the
implementation in [Chapter 3, *The Shape of an Emulator*](ch03-the-shape-of-an-emulator.md).

### Comparing source code

Compare `src/rom.c` in Ciaran Anscomb's XRoar with MAME's
`hash/coco_cart.xml`. When the two projects disagree about a game's target
machine, see `crates/coco-core/src/rom_db/cartridges.rs`. For RGB-DOS and
offset HDB-DOS checksums, `rom_db.rs` cites VCC 2.1.9.1 in the Color
Computer Archive. For the other system ROMs it cites MAME as of July 2026.

In the [MAME source tree](https://github.com/mamedev/mame), open
[the CoCo 3 address map](https://github.com/mamedev/mame/blob/master/src/mame/trs/coco3.cpp).
Look for William Astle's experiment with the interrupt vectors. Page 28 of
*Super Extended BASIC Unravelled II* would lead you to look for the same
bytes at `$BFE0` and `$FFE0`. Follow Astle's result back to
`crates/coco-core/src/bus/regs.rs` to see why CoCoVM always reads the top
32 bytes from internal ROM.

Record the MAME version with your trace. See the comparison with MAME 0.289
in `crates/coco-core/tests/ssc/sound_duration.rs`.

| Question | MAME sources |
| --- | --- |
| What decodes the address? | In `src/mame/trs/`, see `coco.cpp`, `coco12.cpp`, `coco12_m.cpp`, `coco3.cpp`, `coco3_m.cpp`, `gime.cpp`, `gime.h`, and `coco_vhd.cpp`. |
| When does the processor wake? | In `src/devices/cpu/m6809/base6x09.lst`, compare `CWAI` and `SYNC`. |
| Which chip drives the line? | `6821pia.cpp`, `6883sam.cpp`, `6883sam.h`, `mc6847.cpp`, `mc6847.h`, and `mos6551.cpp`. |
| Which cartridge answers? | In `src/devices/bus/coco/`, see `coco_pak.cpp`, `coco_multi.cpp`, `coco_max.cpp`, `coco_rs232.cpp`, `coco_fdc.cpp`, and `meb_rtime.cpp`. |
| How does a sector reach the controller? | `jvc_dsk.cpp` and `os9_dsk.cpp` describe the images. Follow the command in `wd_fdc.cpp` and `wd_fdc.h`. |
| Which chip makes the sound? | Pair `coco_gmc.cpp` with `sn76496.cpp`, and `coco_ssc.cpp` with `ay8910.cpp`, `ay8910.h`, and `sp0256.cpp`. See `coco_orch90.cpp` for stereo. |
| Where does a printed byte go? | Follow the serial line into `src/devices/bus/rs232/printer.cpp`. |

For John Linville's Games Master Cartridge, choose the SN76489A variant
in `sn76496.cpp`. For the AY volume steps, follow Matthew Westcott's
ZX Spectrum measurements through MAME's `ay8910.cpp` (`build_single_table`)
to CoCoVM's AY-3-8913.

CoCoVM's `NOTICE.md` identifies Nathan Woods's MC6847 fonts, fixed palette,
and NTSC RG6 artifact decoder in `src/devices/video/mc6847.cpp` and
`mc6847.h`. His GIME fonts and composite palettes come from
`src/mame/trs/gime.cpp`. If you test a CoCoVM palette against the table it
came from, you can catch a copying error. Both copies can still give you
the same wrong color.

For the Speech/Sound Cartridge, follow hap and Tim Lindner's
`tms7000.cpp`, `tms7000.h`, and `tms7000op.cpp` in
`src/devices/cpu/tms7000/` alongside Tim Lindner's `7000dasm.cpp`.
See `crates/tms7000/NOTICE` for the BSD-3-Clause terms. For the speech
synthesizer, the comments in `sp0256.rs` trace Joe Zbiciak's decoder
through Tim Lindner's MAME port.

For the shape of the case, `NOTICE.md` credits
ericomont's [TRS-80 Color Computer 2](https://skfb.ly/6V6IL) model under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Operating systems and protocols

### NitrOS-9 and DriveWire

Start with the [NitrOS-9 source](https://github.com/nitros9project/nitros9/tree/0c9940f).
The comment in `crates/coco-core/src/wd1773.rs` explains how Disk BASIC's
`DSKCON` could read a sector while NitrOS-9's `boot_1773.asm` lost the first
byte.
Compare `emudsk.asm` for a virtual hard disk with `rbdw.asm`, `dwio.asm`,
and `dwcheck.asm` for DriveWire. The boot tests use the Level 2 3.3.0
Becker image and L. Curtis Boyle's
[NitrOS-9 Ease of Use](https://www.lcurtisboyle.com/nitros9/nitros9.html)
1.0.1 for the 6809 (`68EMU.dsk` and `68SDC.VHD`).

To trace a print job, print to `/P` and close the last path.
At NitrOS-9 revision `0c9940f`, follow `level1/modules/scdwp.asm` to
`OP_PRINTFLUSH`. Look up “Printing” in the
[DriveWire specification](https://github.com/DrPitre/DriveWire/blob/a795310/DriveWire%20Specification.md) (`a795310`),
then find the opcode in the [DriveWire 4 Java server](https://github.com/qbancoffee/drivewire4/tree/4e57ffe)
(`4e57ffe`), in `DWDefs.java` and `DWProtocolHandler.java`.

For “Virtual Serial Channels,” compare `defs/drivewire.d`, `scf.d`,
`scf.asm`, and `scdwv.asm` with `DWVSerialPorts.java` and
`DWVSerialPort.java`. For the `dw` command, follow `level1/cmds/dw.as`
into `DWUtilDWThread`. For disk and directory commands, see
`DWCommandList.parse` and its handlers
`DWCmdServerDir`, `DWCmdServerList`, `DWCmdDiskShow`, `DWCmdDiskInsert`, and
`DWCmdDiskEject`. For “Named Objects,” compare
[pyDriveWire](https://github.com/n6il/pyDriveWire/tree/9c85a9f) (`9c85a9f`,
`_isNamedObjDrive`) with the DWLOAD client in
[FujiNet's configuration program](https://github.com/FujiNetWIFI/fujinet-config),
`src/coco/cfgload/dwload_cmoc.c`. CoCoVM's `tests/drivewire_named.rs`
explains how it exercises the transaction in place of CoCoBoot.

### The Model Context Protocol

Check the version your client negotiated. Read the
[JSON-RPC 2.0 specification](https://www.jsonrpc.org/specification)
alongside the Model Context Protocol editions of
[November 2024](https://modelcontextprotocol.io/specification/2024-11-05),
[March 2025](https://modelcontextprotocol.io/specification/2025-03-26), and
[June 2025](https://modelcontextprotocol.io/specification/2025-06-18).
For resource templates, see [RFC 6570](https://www.rfc-editor.org/rfc/rfc6570),
level 1. For the HTTP challenge and the reply, read
[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), §§2.1 and 3, with
[RFC 9110](https://www.rfc-editor.org/rfc/rfc9110), §11.1.
