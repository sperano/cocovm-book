# Preface

The Tandy Color Computer 3 was the computer I grew up with. Decades later I
wrote an emulator for it in Rust and called it CoCoVM. Of all the questions
I thought I'd have to answer to get my old computer back, one I didn't
anticipate was how long to hold down a key.

Press `A` at the Color BASIC prompt and let go. There's the letter.

Now try to write the part of the emulator that presses the key for you. You
know how to put a key down and how to let it up. Put the two calls next to
each other and you'll have a splendidly fast typist. If the processor hasn't
had a turn in between, BASIC will miss every letter.

So you let the processor run. How long? A trip around whatever loop it's in?
One pass of the beam down the television screen? What if BASIC is still busy
printing the answer to the last question you asked it? Somewhere on the way
to getting one letter onto the screen you've had to learn how the keyboard
is wired, how the ROM scans it, and who gets to decide when time passes in a
Rust program.

That's how I like to study a computer. Pick something you can see it do,
build enough of a model to try it, and pay attention to the first surprise.
The Color Computer and the program that pretends to be one are the two
subjects of this book. I've kept them close enough together that you can
follow a question from one to the other.

## Who Should Read This Book

If you can read a function in C, Go, Java, or Python, you can follow the
Rust here. We'll look at a Rust idiom when it makes a difference to the
design. Consider the first argument of a method that reads memory, for
instance. Does it have permission to change the machine?

You can meet the 6809 here for the first time. If you've never read assembly
language, keep a pencil handy. It's worth doing a few instructions on paper,
especially the ones where the processor changes a register on its way to
fetching a byte. You'll soon be able to look at a trace and tell which
address it ought to have visited.

## What You Can Learn from One Byte

The debugger shows you `$FF` at `$FF00`. Is the keyboard working?
To find out, check what the program wrote to two other addresses.

With I/O enabled, `$FF00` takes you to port A of the first peripheral
interface adapter (PIA0). Bit 2 of the control register at `$FF01` decides
what you get there. Clear it and you can read which pins are inputs and
which are outputs. Set it and you can read the port.

Seven pins carry the keyboard rows. The eighth gives you the result of
a voltage comparison for the joysticks. A test that compares the whole
byte with a constant could fail because someone moved a joystick.

Here's a prediction you can check against the drawing of the keyboard in
Figure 9-3 of [Chapter 9, *The PIAs: Keyboard, Joysticks, and the Lines Between*](ch09-the-pias.md). Let BASIC set up the ports. With no other
keys or buttons down, hold `A` and watch bit 0 of the row
input. It goes low when BASIC selects column 1 by driving bit 1 of port B
low. When it selects only column 2, the row goes high again, even
though your finger hasn't moved. If you keep a log of the reads alone, the
key will seem to come and go. Keep the writes to `$FF02`
alongside them and the pattern makes sense.

There's a catch if you decide to add a memory window to your emulator to
watch this happen. Reading the port clears interrupt flags. You could lose
an interrupt every time you repainted the window.

Open `crates/coco-core/tests/debug.rs` and find
`peek_does_not_clear_pia_flags`. The test sets a flag and inspects
the port twice through the debugger. The flag survives both inspections.
A single read by the processor clears it.

You can follow the answers into the source even if you never write a second
BASIC program. For the complete list of settings, keep CoCoVM's
`README.md` handy.

## How the Book Fits Together

**Part I** (*Orientation*) puts a CoCo 2 beside a CoCo 3. Try the
same command on both. Then open the Rust workspace and follow one
instruction.

**Part II** (*The Processor*) gives you the MC6809 from both sides
of the bus. You can work out what an instruction ought to do, implement it,
and check your result down to the cycle count.

**Part III** (*Memory, Time, and Glue*) gives the processor a machine to talk
to. The memory controllers decide what answers an address. The clocks
determine when the processor gets another turn. The two PIAs bring the
keyboard and joysticks within reach of a handful of instructions.

**Part IV** (*Video*) follows a byte of memory through the
MC6847 or the GIME and out to the display. Leave the byte alone, change the
kind of display, and you can get a different color.

**Part V** (*Sound*) starts with a program that has to keep writing
samples to a digital-to-analog converter to sustain a note. In the
Sound/Speech Cartridge, a second processor runs the firmware that turns
your text into speech.

**Part VI** (*Storage and Peripherals*) takes you from the tones on a cassette
to the sectors on a disk. You'll see how several cartridges share one
connector and what it takes to put one character on a printer.

**Part VII** (*The Desktop Application*) brings the host computer back into the
picture. You can run two machines side by side, save one while it waits for
a keystroke, and ask another program to type at the other keyboard.

**Part VIII** (*Craft*) follows a change to the emulator out
to the people who run it. How do you settle a disagreement between two
references? How much time does the change cost? What travels with the executable?

The [Afterword](afterword.md) asks how much of this work you can hand to
an AI coding agent. Try the opening question. With the slot empty and
external ROM selected, what does `LDD $C000` load into D?

## Three Ways Through the Book

### You want to understand the hardware

Start with [Chapter 1, *Meet the Color Computer*](ch01-meet-the-color-computer.md) and the two starter machines in
[Chapter 2, *A Tour of CoCoVM*](ch02-a-tour-of-cocovm.md). Leave one at the prompt. If you remember typing on a
CoCo, try to draw the circuit that tells BASIC you've pressed a key. You can
begin with one switch and two wires. What happens if you hold a second key
in the same row?

Go straight to [Chapter 9](ch09-the-pias.md) and find `A` in the matrix.
Trace the row back to the chip, then use [Chapter 7, *The Address Space: SAM and the GIME MMU*](ch07-the-address-space.md) to see how the
bus decodes `$FF00`. [Chapter 8, *Keeping Time: Clocks, Scanlines, and Interrupts*](ch08-keeping-time.md) follows the horizontal
sync signal into the same adapter.

Follow a byte to the screen through [Chapter 10, *The MC6847 VDG: Text, Semigraphics, and PMODE*](ch10-the-mc6847-vdg.md),
[Chapter 11, *The GIME: CoCo 3 Graphics*](ch11-the-gime.md), and [Chapter 12, *Through a Television: Composite Video, Artifacts, and Presentation*](ch12-through-a-television.md). For sound, follow a sample
through [Chapter 13, *Making Noise: The DAC, the Beeper, and the Audio Pipeline*](ch13-making-noise.md) and listen to what the cartridges add in
[Chapter 14, *Sound Chips and Synthetic Speech*](ch14-sound-chips-and-synthetic-speech.md). To take a program to another machine, follow the tour's
tape and disk exercises into [Chapter 15, *Cassettes*](ch15-cassettes.md) and [Chapter 16, *Floppy Disks: The WD1773 and the FD-502*](ch16-floppy-disks.md). Keep
[Appendix A, *CoCo I/O Register Reference*](appendix-a-io-registers.md) open beside the device chapters. It gives you a way back
into the book when all you have is an address.

### You want to build an emulator

Start with [Chapter 3, *The Shape of an Emulator*](ch03-the-shape-of-an-emulator.md). Draw the boundary between the processor and
the bus before you read the Rust declaration. Which side should know that a
read can clear an interrupt? Which side should know how long an instruction
takes?

Read [Chapter 4, *The MC6809 Programmer's Model*](ch04-the-mc6809-programmers-model.md) and [Chapter 5, *Building the CPU Core*](ch05-building-the-cpu-core.md) together. Take one indexed
instruction and predict the address, the value of the index register
afterward, and the cycle count. Check your arithmetic in [Appendix B, *MC6809 Opcode Map and Cycle Table*](appendix-b-mc6809-opcodes.md).
Compare two traces by hand as you read [Chapter 6, *Trusting the CPU*](ch06-trusting-the-cpu.md). The first mismatch shows you the damage. Which instruction did it?

Work through Part III before you add a device. Pick one whose output you can
recognize. In [Chapter 19, *Printers, Serial Ports, and the Clock*](ch19-printers-serial-ports-and-the-clock.md) you can follow a character from a series of
timed writes to a dot on paper. To see how two devices share a connector,
follow the slot selectors in [Chapter 17, *Cartridges and the Multi-Pak Interface*](ch17-cartridges-and-the-multi-pak.md).

Read [Chapter 25, *Verifying Against Reality*](ch25-verifying-against-reality.md) while you still have a small machine and a short
list of things it ought to do. Save a workload you can run again. When you
reach [Chapter 26, *Performance*](ch26-performance.md), you'll have something of your own to measure.
[Chapter 27, *Building, Packaging, and Releasing*](ch27-building-packaging-and-releasing.md) takes you from the workspace to a program someone else
can install.

### You want a machine you can experiment on

Start with the staircase in Listing 2-4 of [Chapter 2](ch02-a-tour-of-cocovm.md). Follow the
tour through the cassette exercise. Later, save a state while BASIC waits
for the number of rows. Give it one answer, load the state, and give it
another. Let the program finish. Rewind the tape, type `CLOAD`,
and look at the program with `LIST`. You have all the lines.
Type `RUN` to get the question back. Which copy remembered
where you were?

[Chapter 21, *The Virtual Machine Manager*](ch21-the-virtual-machine-manager.md) and [Appendix C, *Machine Definition File Reference*](appendix-c-machine-definition.md) show you what you can give a new
machine before you turn it on. [Chapter 22, *Save States*](ch22-save-states.md) explains what a snapshot
remembers about a running program. For a closer look, use [Chapter 23, *The Debugger*](ch23-the-debugger.md)
to stop at a particular instruction. [Chapter 24, *Driving the Machine from Outside: The MCP Server*](ch24-the-mcp-server.md) and
[Appendix D, *MCP Tool Reference*](appendix-d-mcp-tools.md) show you how to repeat the experiment from a client that speaks
the Model Context Protocol (MCP).

Paste the program again to see what became of our fast typist. Follow the
paste from [Chapter 20, *The Frontend: Windows, Frames, and Real Time*](ch20-the-frontend.md) back to [Chapter 9](ch09-the-pias.md). Find the counter
that tells CoCoVM the guest has scanned the column. What happens if the guest never looks?

For one more pair of reads, turn to the Becker port in
[Chapter 18, *Hard Disks and DriveWire*](ch18-hard-disks-and-drivewire.md). Which register tells you that DriveWire has a byte
waiting? Which one takes that byte out of the queue? Before you try this on a CoCo 3, look for `io_peek` in
`crates/coco-core/src/bus/peek.rs`. Does the debugger even ask
DriveWire for the byte?

On any of these trips, the [Glossary](glossary.md) gives you a short definition
and a way back to the discussion. [Appendix E, *Further Reading*](appendix-e-further-reading.md) pairs the manuals with
the experiments and source files that use them.

## Conventions Used in This Book

*Italic* marks a term as we define it. `Constant width` marks a name in
the source, a file, a command, or something you type. **Bold**
marks a control you can choose in the application.

A dollar sign introduces a hexadecimal number. The keyboard port at
`$FF00` is the same address you see as `0xFF00` in
Rust. A percent sign introduces a binary number. In `%00000100` the
single one is in bit 2. We count from bit 0 at the right.

A *field* is one vertical pass of the beam, about 60 per second on an NTSC
machine. A *frame* is what the desktop application draws. If the display on
your desk updates twice as often as the CoCo, you'll see why the distinction
matters.

A *machine* is the configuration you keep in the manager. Start it and you
have a *virtual machine*, or VM. You can shut down the VM and come back
tomorrow to find the machine in your list.

Look for **Tip:** when you want something to try,
**Note:** for a detail you can come back to, and **Warning:**
before a step that could cost you data.

## Using the Code

The [CoCoVM source](https://github.com/sperano/cocovm) is public. The examples follow commit
`c0d4ca7` of December 25, 2026, from the 0.9.0 workspace with
unreleased changes. [Chapter 2](ch02-a-tour-of-cocovm.md) shows you how to check out that
revision and run it.

The paths in listing captions start at the root of that checkout. The Rust
listings quote the source. In an excerpt, `// ...` marks a cut.
The captions also tell you when you're looking at an original program to
type or an example of a conversation with the emulator.

From the workspace root, run `cargo test -p mc6809 --test indexed`.
Pick a case in `crates/mc6809/tests/indexed.rs` and work it out on
paper before you read the assertions. These tests run without a ROM.

To get to the BASIC prompt you'll need ROM images. CoCoVM offers to download the
runtime assets on first launch. The source repository omits the copyrighted
ROMs. The tour also shows you when to fetch the separate NitrOS-9 disk
images.

The core and desktop crates use the GNU General Public License, version 3 or
later. The `mc6809` crate offers a choice of MIT or Apache 2.0.
The `tms7000` crate offers the same choice for its own code and
carries the BSD 3-Clause terms for the parts adapted from MAME. See
`NOTICE.md` and [Chapter 27](ch27-building-packaging-and-releasing.md) for the details.

## Acknowledgments

I'm grateful to the MAME contributors whose work CoCoVM uses under the BSD
3-Clause license. That work includes the MC6847 and GIME fonts, the
composite palette tables and the artifact color decoder by Nathan Woods, and
the TMS7000 core and disassembler by hap and Tim Lindner. CoCoVM adapts its
cartridge database from Ciaran Anscomb's XRoar, and both projects helped me track down bugs. A trace from MAME gives me a way to ask where two machines
first went their separate ways. XRoar gives me another implementation to
consult when I'm trying to decide which one took the wrong turn.

My thanks also go to the authors of the *Color Computer 3 Service Manual*
and of *Super Extended BASIC Unravelled II*, to Sock Master for his GIME
register reference, to William Astle for his work on the CoCo 3's hardwired
vector page, and to the NitrOS-9 project, whose drivers are the most
demanding test of an emulated disk controller I know.

And to the Color Computer community, who kept writing software, building
hardware and documenting a machine the rest of the world had moved on from:
thank you for keeping the lights on.
