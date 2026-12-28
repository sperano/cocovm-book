# Preface

The Tandy Color Computer 3 was the computer I grew up with. It had a 6809
processor, a custom video chip Tandy called the GIME, and a keyboard that
was, for the first time in the line, a real keyboard. Decades later I wrote
an emulator for it, in Rust, and called it CoCoVM. This book is about both
of those things: the machine, and the program that pretends to be it.

The two are hard to separate, and I stopped trying. You cannot write a
convincing emulator without understanding what the hardware does, down to
which bits a register reads back and how many cycles a scanline lasts. And
there is no better way to understand a piece of hardware than to build a
model of it and watch where the model disagrees with the real thing. Every
chapter in this book moves between the two: here is what the chip does,
here is how software uses it, here is how CoCoVM models it, and here is how
we know the model is right.

## Who Should Read This Book

This book is for programmers. You might be a professional who spends the
day in a very different world and wants to understand a whole computer,
from the clock crystal to the BASIC prompt. You might be a hobbyist who
owned a CoCo, or wishes they had, and wants to know what was going on
inside the beige case. You might want to write an emulator of your own, for
this machine or another, and would like to see how one is organized,
tested and shipped before you start.

You need to be comfortable reading code. The emulator is written in Rust,
and the listings are Rust, but this is not a Rust book: when a listing
leans on a Rust idiom (a trait, a match on an enum, a borrow that the
compiler would otherwise refuse), the text explains what the idiom buys us
and moves on. If you can read C, Go, Java or Python, you can follow along.

You do not need to know anything about the 6809, the Color Computer, or
hardware in general. Everything the book relies on, it explains first.

## What You Will Learn

By the end of the book you will know how the Color Computer works at the
level of its chips and signals: how the 6809 fetches and executes
instructions, how the SAM and the GIME turn a 16-bit address into a byte of
memory, how a scanline is drawn and a field is timed, how a keyboard matrix
is scanned and a joystick is read with a comparator, how a floppy
controller halts the processor to keep up, and how a cassette stores bits
as tones.

You will also know how an emulator is built. Not a toy, but a program that
boots the real ROMs, runs NitrOS-9 from a virtual hard disk, plays
digitized speech through a modeled speech chip, saves and restores its
whole state, and exposes itself to automation over a network protocol. You
will see the design decisions behind each subsystem, the alternatives that
were rejected, the bugs that were found by comparing traces against other
emulators, and the places where the model is still known to be wrong.

## What This Book Is Not

It is not a user manual for CoCoVM; Chapter 2 is a tour, and the appendices
are references, but the emulator's own documentation is the place for
every setting. It is not a BASIC or OS-9 tutorial, although you will type
some BASIC and boot OS-9. It is not a history of Tandy, although Chapter 1
tells enough of the story to make the hardware's trade-offs make sense.

## How This Book Is Organized

The book has eight parts, and they build on one another in roughly the
order the emulator itself was built.

**Part I, Orientation**, introduces the Color Computer family, takes you on
a tour of CoCoVM, and lays out the architecture of the emulator: three
crates, two load-bearing abstractions, and a scanline-driven clock.

**Part II, The Processor**, covers the MC6809: its programmer's model, the
CPU core that implements it, and the problem of trusting a CPU emulator for
a processor that has no ready-made conformance suite.

**Part III, Memory, Time, and Glue**, is about the chips that hold the
machine together: the SAM and the GIME's memory management unit, the clocks
and interrupts that pace everything, and the two PIAs that connect the
keyboard, the joysticks and most of the signals in between.

**Part IV, Video**, follows a byte of video memory to a pixel on the screen,
through the MC6847 on the CoCo 1 and 2, through the GIME on the CoCo 3, and
finally through the composite video path that produced the famous artifact
colors.

**Part V, Sound**, does the same for audio: the six-bit DAC and the
single-bit beeper, the analog mux, the programmable sound generators in
cartridges, and the Sound/Speech Cartridge, which is a second computer
hiding in a cartridge shell.

**Part VI, Storage and Peripherals**, covers cassettes, floppy disks,
cartridges and the Multi-Pak Interface, virtual hard disks and DriveWire,
printers, serial ports and the real-time clock.

**Part VII, The Desktop Application**, leaves the emulated world for the
host: how the window, the frame loop and the audio stream keep the machine
at real time, how the virtual machine manager keeps machines and templates,
how save states work and defend themselves, how the debugger sees inside,
and how the Model Context Protocol server lets other programs drive the
machine.

**Part VIII, Craft**, is about building software like this: verifying
against reality, measuring performance, packaging for three operating
systems, and an afterword on building an emulator with AI coding agents.

The appendices are references: the I/O register map, the 6809 opcode map,
the machine definition file format, the MCP tools, and further reading.

If you are mostly curious about the hardware, read Part I, then Parts III
through VI. If you want to build an emulator, read Parts I through III
closely, then pick the devices you care about from Parts IV through VI, and
finish with Parts VII and VIII. If you want to use CoCoVM as a tool, read
Chapters 2, 21 and 24.

## Conventions Used in This Book

The following typographical conventions are used:

*Italic* marks a new term where it is defined, a file name, or emphasis.

`Constant width` marks code, identifiers, register names in listings,
commands, and anything you type.

**Bold** marks a label in the user interface you click or choose.

Addresses and byte values appear in the Color Computer's own notation,
with a dollar sign: `$FF20` is the first PIA1 register, `$8C1B` is where
the CoCo 3 ROM begins executing after reset. Inside Rust listings the
values appear as the code writes them, `0xFF20`. Binary values take a
percent sign: `%0110`.

Hardware register and bit names are spelled the way the manuals spell
them: INIT0, MMUEN, HRES, DSKREG. Chips are named in capitals: MC6809E,
MC6883, MC6847, MC6821, WD1773.

A *field* is one vertical pass of the electron beam, about sixty per second
on an NTSC machine; the emulator's clock is counted in fields. A *frame* is
what the desktop application draws on the host display. The book keeps the
two words apart.

Listings are verbatim excerpts of the emulator's source at one fixed
revision, trimmed where marked with `// ...`. Each listing's caption gives
the file and line range so you can read the surrounding code.

> **Note:** A note gives information that is useful but not on the main
> path.

> **Tip:** A tip suggests something to try.

> **Warning:** A warning marks a trap, a way to lose data, or a claim about
> the hardware that has not been verified against a real machine.

## Using the Code

CoCoVM is free software. The emulator's core and desktop crates are
licensed under the GNU General Public License, version 3 or later; the
reusable MC6809 and TMS7000 CPU cores are licensed under MIT or Apache 2.0,
so other projects can adopt them without copyleft obligations. The source
is at <https://github.com/sperano/cocovm>.

The book describes the development tree at commit `c0d4ca7` of December
25, 2026, which carries workspace version 0.9.0 plus changes not yet
released. CoCoVM has not reached version 1.0, and interfaces can still
change; where the text describes something likely to move, it says so.

The ROM images the Color Computer needs are copyrighted and are not part
of the emulator's source repository. CoCoVM offers to download them, with
the other runtime assets, the first time it starts. This book reproduces
no ROM bytes and no pages of Tandy's manuals; where it relies on a manual,
it cites the manual.

## Acknowledgments

An emulator is written on the shoulders of other emulators. CoCoVM reuses,
under their BSD license, several tables and one whole CPU core from MAME:
the MC6847 and GIME fonts, the composite palette tables and the artifact
color decoder by Nathan Woods, and the TMS7000 core and disassembler by hap
and Tim Lindner. Its cartridge database comes from Ciaran Anscomb's XRoar,
and XRoar and MAME together served as the reference machines against which
CoCoVM's traces were compared, instruction by instruction, whenever
something looked wrong.

Many hardware facts in this book were pinned down by people who did the
measuring long before this project existed: the authors of the *Color
Computer 3 Service Manual* and of *Super Extended BASIC Unravelled II*,
Sock Master's GIME register reference, William Astle's investigation of
the CoCo 3's hardwired vector page, and the NitrOS-9 project, whose drivers
are the most demanding test of an emulated disk controller I know. L.
Curtis Boyle's NitrOS-9 Ease of Use distribution gave the emulator an
operating system to boot into on its first day.

And to the Color Computer community, who kept writing software, building
hardware and documenting a machine the rest of the world had moved on
from: thank you for keeping the lights on.
