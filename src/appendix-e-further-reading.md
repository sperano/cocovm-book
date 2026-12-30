# Further Reading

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

## Emulator projects

The project list in CoCoVM's `README.md` gives you several ways to repeat
an experiment. [VCC](https://github.com/VCCE/VCC) and
[OVCC](https://github.com/WallyZambotti/OVCC) concentrate on the CoCo 3.
[XRoar](https://www.6809.org.uk/xroar/) and [MAME](https://www.mamedev.org/)
cover all three generations. For the earlier display hardware, try
[Clock Signal](https://github.com/TomHarte/CLK) or open
[JS Mocha](https://www.haplessgenius.com/mocha/) in a browser.

For the design behind the examples in Chapter 1, read sections 2–4 of
CoCoVM's `DESIGN.md` alongside `crates/coco-core/src/bus.rs` and
`crates/coco-core/src/machine/run.rs`. The design records the proposed
machine. The source and the boot tests show which choices made it into the
revision used in this book.
