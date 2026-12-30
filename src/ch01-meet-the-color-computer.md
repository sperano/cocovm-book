# Meet the Color Computer

The first line of the CoCo 3 greeting in Figure 1-6 takes up 24 of the 32 spaces
available. The same computer can put 80 characters on that line. Why does it
start you off with so few?

Suppose a game puts the last digit of your score in the upper right corner by
writing one byte to memory. How does the game know where the corner is? Who
turns the byte into a digit? How long does the game have to change the score
before the television draws it again? Compatibility with a game like that begins
with the width of a line.

You can follow a byte all the way to the screen with a pencil. We'll work out
the address of that corner on the Color Computer, or *CoCo*, find the chip that
reads it on each generation, and count the processor cycles available while a
television draws one line. Then we'll see how much of the same path you can
check by typing two letters in CoCoVM.

## A Computer from Fort Worth

Tandy in Fort Worth, Texas, and Motorola in Austin worked on a low-cost computer
for a home that already had a display, the color television. Their terminal and
computer designs had a problem in common. Once the processor had put characters
in memory, something had to keep sending them to the set while the processor did
other work. See the [Centre for Computing
History](appendix-e-further-reading.md#origins) for the partnership and [Dan
Knight](appendix-e-further-reading.md#three-generations) for the terminal
design.

Radio Shack introduced the TRS-80 Color Computer in 1980. The entry model paired
4K of *random-access memory* (RAM) with Color BASIC in *read-only memory* (ROM).
The Motorola MC6809E processor couldn't run machine code for the Z80 in a TRS-80
Model I. [Matthew Reed](appendix-e-further-reading.md#origins) reconstructs the
launch from the catalogs.

![The Color Computer line from its introduction to its last Tandy catalog appearance.](images/fig-01-01-timeline.svg)
*Figure 1-1. The Color Computer line from its introduction to its last Tandy catalog appearance.*

The companion chips let the processor and the display take turns with memory.
The MC6883 (SAM) supplied addresses and the MC6847 (VDG) drew characters.
Sharing saved the cost of separate display RAM.
[Chris Lomont](appendix-e-further-reading.md#hardware-and-software) explains the
arrangement in Figure 1-2.

The [CoCo 2 announcement in 1983](appendix-e-further-reading.md#origins) brought
a [smaller board and case](appendix-e-further-reading.md#three-generations).
Some [later boards](appendix-e-further-reading.md#origins) used the MC6847T1 to
display lowercase letters. CoCoVM shares one basic design between the CoCo 1 and
CoCo 2 and offers the two video chips as options on the CoCo 2. See
`crates/coco-core/src/config.rs`.

In 1986 Tandy introduced the CoCo 3. The GIME added 80-column text and an RGB
monitor connection. It came with 128K of RAM. Tandy offered an upgrade to 512K, and
third parties went as far as 2 MB.
[Knight](appendix-e-further-reading.md#three-generations) describes the
upgrades. The MC6809E still had only 16 address lines. We'll see how it reached
all that memory in a moment.

According to Knight, Tandy dropped the computer in 1990. [F. G.
Swygert](appendix-e-further-reading.md#three-generations) found the CoCo 3 in
one more Tandy catalog, in 1991. Figure 1-1 marks both events.

## What Is Inside

Imagine taking the lid off a CoCo 2 and following a wire from the central
processing unit (CPU). You'll soon have a handful of wires to follow. A *bus* is
a set of connections shared by several parts of the computer. Sixteen address
lines let the MC6809E select one of 65,536 locations. Eight data lines carry a
byte in or out. Another signal tells the devices whether the processor wants to
read or write.

The MC6883 *Synchronous Address Multiplexer* (SAM) uses that address to select
the device that should answer. It also supplies the processor's clocks. The
MC6809E takes its timing from outside the chip.
[Lomont](appendix-e-further-reading.md#hardware-and-software) describes the bus
and the clocks.

![The CoCo 1 and CoCo 2 share RAM between the processor and the display.](images/fig-01-02-coco-12.svg)
*Figure 1-2. The CoCo 1 and CoCo 2 share RAM between the processor and the display. The lines group related signals and omit the individual pins.*

ROM keeps its contents with the power off. RAM loses them, but you can change it
as often as you like. BASIC lives in ROM. The program you type goes into RAM. If
you make a mess of your program, you still have the interpreter available to
type it in again.

An address can also select a *peripheral interface adapter* (PIA). The two
MC6821s each give the processor two ports, A and B, with control registers that
tell the chip how to use their pins. A read can tell you which wires a key has
connected. A write can change a voltage at the cassette jack. The processor
issues the same sort of bus request it used to read a program byte. The address
determines which circuit answers. This arrangement is called *memory-mapped
I/O*.

### Following a keystroke

Take your finger off the key for a moment. How does BASIC even know there's a
key there? The switches form a grid. PIA0 drives a pattern on the column wires
through port B. BASIC reads the row wires through port A. Pressing a key joins
one row to one column. Change which column is active and watch when a row goes
low. That pair of coordinates identifies the switch. Software supplies the
character.

A queue of letters would lose the distinction between a held key and a quick
tap. In `crates/coco-core/src/bus/pins.rs` the keyboard, joystick buttons, and a
comparator all contribute to a single port reading.

The comparator lets you measure a joystick voltage by comparing it with a
voltage you choose. PIA1 drives a six-bit *digital-to-analog converter* (DAC).
Pick a value halfway up the range, read the answer on PIA0, and try the midpoint
of the remaining half. Six questions distinguish 64 positions. The same DAC can
play sound or send a signal to tape. [Chapter 9, *The PIAs: Keyboard, Joysticks, and the Lines Between*](ch09-the-pias.md) follows the wiring.

### The second reader of RAM

Once BASIC recognizes the key, it can put the character on the screen by storing
a byte. On the original machine the MC6847 *Video Display Generator* (VDG) turns
that byte into dots. The SAM keeps track of which part of RAM the display needs
and supplies addresses for the video fetches. A program can go off and multiply
two numbers while the same character appears on the television over and over.

You can do the arithmetic for the score now. The ordinary BASIC display has 16
rows of 32 characters. It starts at `$0400`, or 1,024 in decimal. Count the top
left cell as zero. The top right cell is 31 bytes farther along, at `$041F`. The
next byte, `$0420`, starts the second row. The last cell is at `$05FF`. That
gives you a screenful in 512 bytes, an eighth of the original 4K machine's RAM.
[Lomont's screen maps](appendix-e-further-reading.md#hardware-and-software) give
the layout. CoCoVM records the two ends in `crates/coco-core/src/basic_vars.rs`.

If the score appears one row too low, check the game's arithmetic. If the whole
picture moves, check the starting address in the SAM.

### Where the two chips went

On a CoCo 3, look for the SAM and the VDG and you'll come up two chips short.
The GIME (*Graphics Interrupt Memory Enhancement*) chip takes over both jobs. It also supplies a programmable
timer, additional interrupt sources, a palette, and a *memory management unit*
(MMU). The two PIAs keep their familiar addresses. Compare Figure 1-3 with
Figure 1-2, especially the paths out of RAM.
[Lomont](appendix-e-further-reading.md#hardware-and-software) covers the GIME's
compatibility controls and new registers.

![The CoCo 3 combines memory control and video in the GIME.](images/fig-01-03-coco-3.svg)
*Figure 1-3. The CoCo 3 combines memory control and video in the GIME. The processor and the two PIAs keep their jobs.*

The GIME divides the 64K the CPU can name into eight windows of 8K each. Its MMU
lets software choose which block of RAM appears in each window. On a 512K
machine you have 64 blocks to choose from. Two programs can use the same
starting address and see different bytes.

Video has its own starting point in physical memory. Map a block into a CPU
window, draw in it, then map your program's data back in. The display can keep
showing the drawing. [Chapter 7, *The Address Space: SAM and the GIME MMU*](ch07-the-address-space.md) works through the translation.

Figure 1-3 shows separate red, green, and blue (RGB) signals going to a monitor.
A television recovers color from a combined signal. Either way the GIME can
reproduce the old 32-column layout. In 80 columns it can fetch both a character
and a byte describing how to draw it. Our game would have to account for both
the line width and the cell size.

## The Clocks

Your score is in memory. When will someone see it? On a television with a
picture tube the electron beam sweeps from left to right, returns to the left,
and starts the next line. After a pass down the picture it returns to the top.
The pass, including the return time, is a *field*. The set takes its cues for
both returns from the video signal.

NTSC, the North American television standard, carries color on a *subcarrier* at
about 3.58 MHz. The set uses a short burst of that signal on each line as a
phase reference for decoding hue.

Start with a crystal at a multiple of the frequency the television expects and
you can derive the other clocks by counting ticks. The NTSC CoCo 3 starts at
28.636 MHz. On the CoCo 1 and CoCo 2 the SAM starts at 14.318 MHz and divides by
four for color and 16 for the processor. [Alexander, Honaker, and
Lomont](appendix-e-further-reading.md#hardware-and-software) describe the two
arrangements.

![Clock divisions on an NTSC CoCo 3.](images/fig-01-04-clocks.svg)
*Figure 1-4. Clock divisions on an NTSC CoCo 3. The two CPU branches are alternative speeds.*

Read down Figure 1-4. Count eight ticks to get one period of the color
subcarrier. Count 32 to get one ordinary processor cycle. That's four color
periods to a cycle, or about 0.895 MHz for the processor. If you switch the
processor to double speed, a color period takes exactly as long as it did
before. You can get more work done before the beam reaches your score. You can't
make the beam arrive any sooner.

A *scanline* includes the trip back to the left. Allow about 60 fields per
second and 262 lines per field, the nominal NTSC geometry CoCoVM uses. That
gives you about 15,700 lines a second. Divide 894,886 processor cycles per
second by that rate and you get about 57 cycles per line. An instruction can use
several cycles. In the time it takes the television to go from one edge of the
picture to the other and back, you can execute only a handful of instructions.

Count the other way. Divide 192 picture lines by 16 rows of text and you get 12
trips across the screen to draw a digit. Change it halfway through and the top
of a nine can sit over the bottom of a zero.

## The Software

When you turn on a diskless CoCo, which program gets the first turn at the
processor? A tempting place to look is the lowest address, `$0000`. That's RAM.
You'd have to put a program there before you could run it. Instead the MC6809E
reads two locations at the other end of the map, `$FFFE` and `$FFFF`. Together
they give the address of the first instruction. This pointer is called the
*reset vector*.

Read Figure 1-5 from the bottom up. Each label marks the start of a region,
except for `$FFFF`, the last address. Watch the right column. The picture
changes within five instructions.

![What answers a CPU read at power-on in CoCoVM.](images/fig-01-05-power-on.svg)
*Figure 1-5. What answers a CPU read at power-on in CoCoVM. The cartridge window can be empty.*

The diagram follows the read paths in `crates/coco-core/src/sam.rs` and
`crates/coco-core/src/bus.rs`. It assumes a BASIC machine with no active
cartridge. The windows show where the hardware looks even if a socket is empty.
An input/output (I/O) address such as `$FF00` can return keyboard data while the
last 32 addresses on the same page still supply ROM.

### Getting to BASIC

On a CoCo 1 or CoCo 2 the last 32 addresses mirror the end of Color BASIC at
`$BFE0`–`$BFFF`. That puts the vectors where the processor expects them and
leaves a window above BASIC for cartridges.

Color BASIC occupies `$A000` through `$BFFF`. Extended Color BASIC adds graphics
commands in the 8K below it, `$8000` through `$9FFF`.
[Reed](appendix-e-further-reading.md#origins) describes the language upgrades.
[Lomont](appendix-e-further-reading.md#hardware-and-software) maps the ROMs.
CoCoVM decodes the addresses in `crates/coco-core/src/sam.rs`.

The CoCo 3 presents a small puzzle. The right column gives the cartridge a
window at `$C000`. The computer also has 32K of internal ROM starting at
`$8000`. Where did the upper half go?

You can trace the answer in `crates/coco-core/tests/boot.rs`. In the diskless
machine used there, the reset vector sends the processor to `$8C1B`, well inside
the visible half. During the first five instructions the processor writes to the
GIME at `$FF90` and `$FF91` and jumps to `$C000`. By the time it fetches the
instruction there, the GIME has selected internal ROM for the upper half. The
program changes the answer to a bus request it is about to make.

Super Extended Color BASIC adds the CoCo 3 commands. During startup it copies
the interpreter into RAM and patches the copy. The top 32 addresses still read
internal ROM, so the processor can always find the reset vector. See
`crates/coco-core/src/gime/sam_compat.rs` and
`crates/coco-core/src/bus/regs.rs`.
[Lomont](appendix-e-further-reading.md#hardware-and-software) describes the ROM
configurations and the registers in the I/O page.

### Getting a program into the machine

A game cartridge can supply instructions at `$C000`. The connector also carries
I/O signals. You can plug in a whole second computer there. In the Sound/Speech
Cartridge a TMS7040 runs firmware that controls an AY-3-8913 sound generator and
an SP0256-AL2 speech chip. CoCoVM runs that firmware in
`crates/coco-core/src/ssc.rs`.

The FD-502 floppy controller supplies both ROM and I/O registers. At cold start
BASIC checks `$C000` for the disk ROM signature. The cartridge adds Disk
Extended Color BASIC, usually called Disk BASIC. The board's drive latch
responds at `$FF40` and its WD1773 controller at `$FF48`–`$FF4B`. [Chapter 16, *Floppy Disks: The WD1773 and the FD-502*](ch16-floppy-disks.md) follows one
sector into memory.

The Games Master Cartridge adds an SN76489A sound generator. A serial card can
add a 6551 serial interface, and a Disto board can supply an MSM6242 clock. Each
card needs addresses where it can answer without talking over another device.
[Chapter 17, *Cartridges and the Multi-Pak Interface*](ch17-cartridges-and-the-multi-pak.md) follows the signals.

A cassette has no window of its own. The ROM reads a signal through PIA1 at
`$FF20`, times the transitions, assembles bytes, and puts the program in RAM.
The position on tape determines how long you wait for the first byte. The loader
decides where that byte goes.

CoCoVM models two ways of reaching a much larger collection of sectors. With a
virtual hard disk, a driver gives the emulator a sector number and a buffer
address through registers at `$FF80`–`$FF86`. On a read, the data appears in the
RAM the buffer points to. With DriveWire the driver sends a request to a server.
CoCoVM's Becker port uses `$FF41` for status and `$FF42` for data. The server
can live inside the same desktop application. The guest still has to speak the
protocol byte by byte. [Chapter 18, *Hard Disks and DriveWire*](ch18-hard-disks-and-drivewire.md) compares the two paths.

### When BASIC gives up the machine

Microware's OS-9 lets several processes take turns on the processor. Level One
fits them into a 64K address space. On the CoCo 3, Level Two can use the MMU to
change the memory a process sees when it gets its turn. A shell can wait for you
to finish a command while another program runs. NitrOS-9 continues that family
of operating systems. [Knight](appendix-e-further-reading.md#three-generations)
describes the two levels and the relationship between OS-9 and NitrOS-9.

CoCoVM's NitrOS-9 template starts with disk images. The bootstrap loads
operating system modules into RAM. By the time you get a shell prompt, the
operating system decides which pages a process sees. You can no longer count on
finding the display at `$0400`.

### A screen you can measure

Return to the diskless CoCo 3 for Figure 1-6. The greeting names Extended Color
BASIC 2.0. The Super Extended part of the interpreter is already there. The
easiest way to establish this is to ask it to do something an ordinary CoCo 2
can't do.

![A CoCo 3 waits at the Extended Color BASIC 2.0 prompt.](images/fig-01-06-basic-prompt.png)
*Figure 1-6. A CoCo 3 waits at the Extended Color BASIC 2.0 prompt. The display comes from CoCoVM's `screenshots/ss02.png`.*

> **Tip:** On a CoCo 3 at the prompt, type `WIDTH 80` and press
> `Enter`. Type a few letters. Count how much of the line they take up.
> Erase them, enter `WIDTH 32`, and compare. The second command gives
> you back the layout we used to find the score.

BASIC keeps track of its next character in RAM too. In 32-column mode the two
bytes starting at `$0088` hold an address. If the cursor is at the start of the
second line, you expect that address to be `$0420`. In the wider modes BASIC
keeps track of a row and column separately. A debugger that wants to tell you
where the cursor is has to recognize which convention BASIC is using. The
comments in `crates/coco-core/src/basic_vars.rs` trace both conventions to the
ROM routines that use them.

When the picture goes wrong, ask who owns each address. The processor keeps the
address of the next instruction. The GIME holds the starting address of the
picture. BASIC keeps the address of the next letter.

## Why Emulate?

What would you need to find the instruction that changes the last digit of the
score from nine to zero? A copy of the game, a machine that runs it, and a way
to stop time on a write to `$041F`.

CoCo users have had a choice of emulators for a long time. Jeff Vavasour wrote
emulators for DOS. Virtual CoCo ran on the classic Mac OS. MESS grew into part
of MAME. CoCoNut even put a CoCo on Palm OS. The survey in CoCoVM's `README.md`
is a useful way to choose a second machine for an experiment. [Appendix
E](appendix-e-further-reading.md#emulator-projects) links to the projects.

For a CoCo 3 program you can use VCC on Windows or its relative OVCC on Linux
and macOS. XRoar covers the three CoCos and their Dragon relatives, and you can
run it in a browser. MAME has a debugger that lets you follow a program across
devices. For a CoCo 1 or CoCo 2 display problem, Clock Signal gives you another
implementation to study. JS Mocha puts a CoCo 2 in a browser.

The author grew up with the CoCo 3. In `README.md` he describes the appeal of
writing a cycle-counted 6809 machine in Rust and the experiment of building it
with AI coding agents. He also wanted a manager that would let you do everyday
work without editing configuration files.

Try the disk probe with two named machines in the manager. Give one a floppy
controller and leave the other's cartridge port empty. Each *machine* is a saved
choice of model, RAM, ROMs, and peripherals. Start both and each virtual machine
(VM) gets its own processor and memory. You can leave one at the disk prompt
while the other starts.

You'd have a hard time clicking **Pause** soon enough to catch the first jump
into the upper ROM. CoCoVM keeps the model in a Rust package, or *crate*, called
`coco-core`. It runs without a window. The desktop application asks it for a
picture. The boot test asks the same model for the processor's next address.

## What “Accurate” Means Here

Wait for the prompt on a diskless CoCo 3. Find the cursor. Type `A`, then `B`.
The cursor should move two places to the right on the same line. You should
still see the prompt above it.

If the letters appear but the reported cursor stays put, check how the emulator
finds the cursor. If the cursor moves and the picture stays blank, compare the
location BASIC wrote with the one the display reads. If neither changes, did the
processor see the switch close?

### How often the parts meet

*Instruction-level* means the CPU model can finish one instruction and let you
inspect its results before it starts the next one. One instruction can make
several bus requests. Reading an instruction, reading the data it names, and
writing a result are different events. If the destination is a device, a write
can change the meaning of the very next read. Our example at `$C000` depends on
that ordering.

*Cycle-counted* means each instruction also reports how much time it used.
Imagine two routes through a program that leave the processor registers
identical. One route takes a branch around a loop. The other goes around the
loop 100 times. A test of the registers at the exit might pass for both. A test
that reads a running timer there can tell the routes apart.

*Scanline-stepped* tells you how often CoCoVM brings the results together.
Section 4 of `DESIGN.md` proposes a loop that runs the CPU for a line's share of
the field, attends to the devices, and continues down the picture. In
`crates/coco-core/src/machine/run.rs` you can stop after an instruction partway
through that line. The machine remembers how much time it has spent. When you
continue, it spends the rest of the same line's allowance.

We can put a number on the compromise. Start with 894,886 cycles per second and
the model's nominal 59.94 fields per second. Keep only whole cycles and you have
14,929 per field. Divide by 262, keeping whole cycles again, and you get 56.
Earlier we estimated about 57. The lost fraction matters. So does the
instruction that starts with 55 cycles spent and takes five. It finishes at 60.
The emulator ends the line there and starts the next line with a fresh budget.
Carrying the extra four cycles forward would give the next line a different
answer.

The display has its own limits. In `crates/coco-core/src/machine/render.rs` the
CoCo 1 and CoCo 2 renderer takes a snapshot at field end. A CoCo 3 in a native
GIME mode can change the picture from one scanline to the next. Try changing the
border halfway down the display. A test that samples a pixel above the change
and another below it can distinguish those two approaches. You need a finer test
still to place a change halfway across a line. [Chapter 8, *Keeping Time: Clocks, Scanlines, and Interrupts*](ch08-keeping-time.md) works out the
consequences for interrupts and video.

### What you can prove at the prompt

CoCoVM's developers consult the technical manuals to learn what a register is
meant to do. A real ROM supplies a particularly demanding sequence of requests
to that register. A *trace* records what happened in order, so you can compare
two runs starting at the same reset vector. CoCoVM's `README.md` names MAME and
XRoar as comparison machines. Find the first instruction where the traces
disagree and you have a small piece of work to investigate. If you wait until
one emulator draws a blank screen, you'll have a whole boot to investigate
instead.

The boot and cursor tests check different points on that path.
`crates/coco-core/tests/boot.rs` knows where the processor should land after it
changes the ROM map. It can catch an incorrect selection before a single letter
appears. `crates/coco-core/tests/basic_cursor.rs` lets the ROM run until it
finds the prompt. It presses and releases keys through the keyboard model, gives
BASIC time to scan them, and checks the prompt and the cursor's new column. It
repeats the experiment at 40 and 80 columns. That reaches all the way from a
switch in the keyboard matrix to an address chosen by a running program.

You can also have a correct cursor and the wrong shade of green. The cursor test
reads character cells and BASIC's workspace. A color test needs to examine
pixels or the video signal. And a trace comparison can miss a mistake that two
emulators share. One example is already marked in `crates/coco-core/src/sam.rs`.
On the CoCo 1 and CoCo 2 one speed setting lets the processor run faster when it
reads ROM and slow down for RAM. CoCoVM and MAME both approximate that setting
with a global speed change.
[Lomont](appendix-e-further-reading.md#hardware-and-software) describes the
address-dependent setting. A successful comparison between the two programs
leaves the hardware question open.

On the CoCo 2 that digit at `$041F` goes through the SAM and the VDG. On the
CoCo 3 it goes through the GIME. The game can use the same address because the
newer machine starts out with the same 32 columns.

In [Chapter 2, *A Tour of CoCoVM*](ch02-a-tour-of-cocovm.md), you'll start the two machines side by side.
Try the width experiment again. This time see what the CoCo 2 makes of a request
for 80 columns.
