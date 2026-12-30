# A Tour of CoCoVM

On a CoCo 3, the command `WIDTH 80` makes the letters shrink. Give the
same command to the CoCo 2 beside it and BASIC complains about your syntax.
Which letter would you change?

Now try a different test. Write a program on the CoCo 3, turn it off, and
see if the CoCo 2 can run the program. Each computer has its own memory and
its own disk. You can carry a cassette from one to the other. The program
takes ten lines, and you can tell by looking at the bottom line of its
output whether it worked.

Once you have it running, try to catch it halfway through. Can you shut the
lid of your laptop, come back the next day, and answer a question BASIC
asked you yesterday? Can you answer it twice, differently each time?
You'll use the tape deck, the VM toolbar, and the machine manager to see
how much of a running program each one can keep.

## Installing CoCoVM

For the shortest trip to BASIC, pick the archive for your computer from
[CoCoVM releases](https://github.com/sperano/cocovm/releases). The controls
in this chapter follow revision `c0d4ca7`. If your release looks different,
you can build that revision from source.

On **macOS** 11 or later, choose the Apple silicon or Intel download to
match your Mac. Unpack it, move the signed `cocovm.app` to **Applications**,
and open it. On **Linux**, choose the x86-64 or 64-bit Arm archive. Unpack
it and run `./install.sh` from the extracted directory. The script puts the
executable, desktop entry, and icon under `~/.local`. Launch CoCoVM from
the desktop or run `~/.local/bin/cocovm`. On **Windows** x86-64, extract the
archive to a folder you want to keep and open `cocovm.exe`.

### Building the book's version

If you've already opened the application, skip ahead to the first download.
For a source build you'll need Git, Rust, and a few tools specific to your
computer. Cargo builds the desktop window and its audio and gamepad support
along with the emulator. Even if you plan to type every command on the
keyboard, the gamepad library needs its development files.

On macOS, run `xcode-select --install` and let the Command Line Tools
installer finish. On Windows, install Git for Windows and select **Desktop
development with C++** in Microsoft C++ Build Tools. That gives Rust the
linker and Windows SDK it needs. On Debian or Ubuntu, use Listing 2-1.

```sh
sudo apt-get update
sudo apt-get install git build-essential pkg-config \
  libasound2-dev libudev-dev libxkbcommon-dev libwayland-dev \
  libxcb-render0-dev libxcb-shape0-dev libxcb-xfixes0-dev
```
*Listing 2-1. Install the Debian or Ubuntu build dependencies (`BUILD.md`, lines 23–26).*

The second command continues across three lines. Keep the backslashes if you
paste it. If the build later complains that it can't find `libudev.pc`,
check that the package containing it, `libudev-dev`, installed successfully.

Install Rust through [rustup](https://rust-lang.org/tools/install/) on all
three platforms. Use the default MSVC toolchain on Windows and open a fresh
PowerShell window. In PowerShell or a terminal, choose a directory for the
source tree and run Listing 2-2.

```sh
git clone https://github.com/sperano/cocovm.git
cd cocovm
```
*Listing 2-2. Get the workspace and enter it (`BUILD.md`, lines 50–51).*

The second command puts you at the root of the workspace. To follow the
book exactly, run `git checkout c0d4ca7` there, then use Listing 2-3.

```sh
cargo run
```
*Listing 2-3. Build and launch the desktop application (`BUILD.md`, line 57).*

Cargo compiles the program and opens the manager. Keep that terminal open
while you work. For a copy you can launch again without Cargo, run
`cargo build --release` after quitting. Look in `target/release` for
`cocovm` or, on Windows, `cocovm.exe`. On the Mac this gives you the bare
executable. The signed application bundle takes a separate packaging step.

## The First Download

On first launch the **Download required files** dialog tells you what
CoCoVM needs to start a machine. Choose
**Download** and watch the progress bar in Figure 2-1. If a transfer fails,
expand **Show details** and retry. **Cancel** quits the application.

`TODO(screenshot): Capture the first-run Download required files dialog during the bundle transfer with the progress bar and download prompt visible.`

*Figure 2-1. CoCoVM fetches the runtime assets on first launch.*

The CoCo reads its first instructions from a read-only memory chip, or
*ROM*. The Rust code knows how to fetch an instruction from that chip.
The bytes the processor should find there come from a ROM image. That's
why a successful build can still leave you a download away from BASIC.
The source licenses cover the emulator. The ROMs have their own copyright
holders.

The bundle includes system ROMs, cartridge images, and pictures for the
welcome pane. CoCoVM checks for missing files at startup. You can see
the distinction between what you downloaded and what you create by opening
two folders on your computer.

| What to look for | Linux and macOS defaults | Windows default |
| --- | --- | --- |
| Configuration | `~/.config/cocovm` | `%APPDATA%\spe\cocovm` |
| Data | `~/.local/share/cocovm` | `%APPDATA%\spe\cocovm` |

In the configuration folder, find `config.toml` and the `machines` directory.
In the data folder, open `assets` and look for `roms`, `cartridges`, and
`images`. Go up a level and you'll find another `machines` directory on
Linux and macOS. Look inside the folder for `coco-3-disk-basic`.
Its configuration file describes a disk
drive. Its data folder holds the disk that goes in the drive. You'll use
that distinction again when you make a template.

The disk images for NitrOS-9 come separately. You can finish the tape
experiment with the first download alone.

## Two Machines in the Manager

Click the space below the last machine in the list. With the selection
empty, the welcome pane shows a photograph and instructions for creating
a machine. Click **CoCo 3 Disk BASIC**. The photograph gives way to the
details of a computer you can edit. Under **General**, find its name and
the short identifier below it. CoCoVM calls this identifier a *slug*.
It also serves as the filename without the `.toml` extension.

Look at **Display** and **Devices**. This CoCo 3 has 512K of RAM, an RGB
monitor, and an FD-502 disk controller. Click **CoCo 2 Disk BASIC** and
compare. You get 64K and a composite display. Both machines have Disk
BASIC 1.1 and a blank disk in drive 0. Changes you make in the detail pane
are saved automatically, so leave the settings alone for now.

With the CoCo 2 selected, hold `Shift` and click the CoCo 3. Compare the
two views in Figure 2-2. The pane now shows how many machines you selected.
Click **Start** on the manager toolbar.
Each machine gets its own window. Move them so you can read both screens.

`TODO(screenshot): Capture both starter rows selected with the multiple-selection pane, then the same manager with only CoCo 3 Disk BASIC selected and its General details visible. Pair the two crops.`

*Figure 2-2. The selection determines which machines the toolbar controls and which properties the manager shows.*

Watch the labels beside the previews. **Powered Off** means the manager
has a definition ready to start. **Running** means there's a live virtual
machine, or *VM*. **Suspended** means CoCoVM has saved a place for you to
resume. A machine can keep that last label even after you close its window.

> **Tip:** If you've used CoCoVM before and either starter is missing,
> click **New**, choose its Disk BASIC template, and click **Create**.
> The starter list is a first-run convenience. Removing a machine is a
> lasting change.

## A Keyboard and an OK

Wait for `OK` in both windows. Compare your CoCo 3 with Figure 2-3.
The greeting in Figure 1-6 of
[Chapter 1, *Meet the Color Computer*](ch01-meet-the-color-computer.md) came from a
diskless CoCo 3. Here the disk controller's ROM gets a word in too. Look
for Disk BASIC in the greeting. The toolbar above the screen controls the
VM. Below it, the status bar tells you what's plugged in. Find the
keyboard icon there and read the mode beside it.

`TODO(screenshot): Capture the CoCo 3 Disk BASIC starter at its first OK prompt with the full VM toolbar, keyboard mode, display, cassette, and drive 0 visible.`

*Figure 2-3. A CoCo 3 waits for input between the toolbar and the status bar.*

### Two meanings of a key

Give the CoCo 3 window focus. Choose **Positional** from the keyboard
menu and press `F10` to see Figure 2-4. The layout shows which key on your
keyboard operates each CoCo key. Find the `2`. The character above it is a
double quote. Close the layout and hold
`Shift` as you press `2` on the number row. On a US keyboard you might
have expected an at sign. The CoCo has an entire key of its own for that.

`TODO(screenshot): Capture the F10 CoCo 3 key layout in Positional mode with the host legends, Shift, 2, and the dedicated @ key readable.`

*Figure 2-4. The positional layout shows both keyboards on one set of keys.*

Erase the quote with `Backspace`. Press `F12` to switch to **Symbolic**.
Try the key combination you use to type a double quote in a text editor.
CoCoVM now works backward from the character to the keys that produce it.
For a game whose instructions tell you to steer with a cluster of keys,
you may care a great deal where those keys are. For typing a program full
of punctuation, choose **Symbolic**. You can also select either mode from
the keyboard menu. Erase the second quote before going on.

Type `PRINT 2+2` and press `Enter`. You should see a 4 and another `OK`.
Try the experiment from [Chapter 1](ch01-meet-the-color-computer.md).
Type `WIDTH 80` on the CoCo 3. Now give the CoCo 2 window focus, select
**Symbolic** there too, and enter the same command. When the CoCo 2
reports a syntax error, try `PRINT 2+2`. You get the same 4 as before.
The keystrokes got through. The two versions of BASIC understand
different sets of commands.

Return to the CoCo 3 and type `WIDTH 32`. Press `Enter` after each command
or numbered line.

### A program you can recognize at a glance

Type line 10 of Listing 2-4. Nothing clears. Type `LIST` and you'll see
where the line went. A number at the beginning tells BASIC to keep the
line for later. Enter the remaining lines, or copy lines 20 through 100
and paste them into the VM with `Command-V` on macOS or `Ctrl-V` elsewhere.

```basic
10 CLS
20 PRINT "HOW MANY ROWS"
30 INPUT N
40 A$=""
50 FOR I=1 TO N
60 A$=A$+"X"
70 PRINT A$
80 NEXT I
90 PRINT "DONE"
100 END
```
*Listing 2-4. A staircase with a height you choose at the keyboard (original Color BASIC program, lines 10–100).*

Watch the cursor work its way through the paste. CoCoVM presses and
releases keys for you in either keyboard mode. A newline presses `Enter`.
If the last line is still sitting at the cursor, press `Enter` yourself.
Wait for the queue to drain before typing `LIST`. Check the two straight
quotes on line 40. Curly quotation marks from a word processor have no
place on the CoCo keyboard and can disappear during a paste.

Type `RUN`. Now line 10 clears the screen and line 30 waits for an answer.
Enter `6`. You should get a staircase with one `X` on the first row and six
on the last, followed by `DONE`. Line 40 starts with an empty string.
Each trip through line 60 adds one character to the string you printed
last time. What would happen if you emptied the string inside the loop?

Try it. Type `55 A$=""` and run again with the same answer. All six rows
now consist of a single `X`. Type `55` by itself and press `Enter` to delete
that line. Check with `LIST`, then run once more. You'll want the staircase
back before you record it.

## Taking a Program to Another Computer

Click the cassette icon at the bottom of the CoCo 3 window. It reads
**No tape**. Choose **New Tape…** and give the new file a name you can
find again, say `stairs.cas`. Pick a fresh name if that file already
exists. The deck now holds a blank tape.

At the prompt, enter `CSAVE"STAIRS"`. Watch the cassette icon turn red
as the motor runs. The reels turn and the position advances. Wait for
`OK`, open the cassette menu again, and choose **Eject Tape**. Ejecting
finishes any pending recording and writes it to the file. If CoCoVM
reports a write error, keep the VM open and resolve it before continuing.

Why give the program two names? You chose `stairs.cas` in a file dialog on your
computer. The CoCo put `STAIRS` in a header on the tape. You could rename
the file in your desktop file manager and the CoCo would still find
`STAIRS` when it read the header.

### Try it: Power off between the save and the load

Close the CoCo 3 window. Choose **Shut down** and click **Close**.
Check for **Powered Off** in the manager. Select the CoCo 3 alone, click
**Start**, and
type `LIST` at the new prompt. You should get back to `OK` without seeing
a single numbered line. That empty listing is part of the experiment.
It rules out the most convenient explanation for a successful load.

Choose **Insert Tape…** from the cassette menu, pick `stairs.cas`, and
choose **Rewind Tape**. Enter `CLOAD`. An unnamed load looks for the next
program, so the starting position matters. If the deck sits at the end of
the tape, there's nothing ahead of the head to read. Watch the position
advance, wait for `OK`, and type `LIST`. Check line 60 and the absence of
line 55. Type `RUN` and answer `6`.

Now eject the tape, switch to the CoCo 2, and repeat **Insert Tape…**,
**Rewind Tape**, `CLOAD`, and `RUN` there. Try four rows. The CoCo 2 that
objected to `WIDTH 80` can draw the very same staircase. You've learned
something about the program's requirements by running it on the smaller
machine.

> **Note:** You can see a shorter version of this experiment in
> `crates/coco-core/tests/cassette.rs`. The test records a program, checks
> the blocks, and runs the program after loading it. The CoCo 2 has its
> own round trip in `crates/coco-core/tests/coco2_boot/cassette.rs`.
> These tests need ROMs. A pass through the menus adds a check of the
> host file that you'll carry from one window to the other.

### Put the same program in a directory

Back on the CoCo 3, click the floppy icon in the status bar. The starter
already has a disk in drive 0. To keep that image intact, choose
**New Blank Disk in Drive 0…** and give the new disk a name, `tour.dsk`.
Check the name beside the drive icon before you proceed.

> **Warning:** `DSKINI0` formats the disk in drive 0. It destroys any
> files already on that disk. Use the new, disposable image for this step.

Enter `DSKINI0` and watch the drive light. Wait for `OK`, then enter
`DIR`. You've given Disk BASIC an empty directory to read. Enter
`SAVE"STAIRS"` and repeat `DIR`. Find `STAIRS` with the extension `BAS`.
The disk now has a way to tell you what's on it before you load anything.

Eject drive 0 through the floppy menu. Choose **Insert Disk in Drive 0…**
and open `tour.dsk` again. Type `NEW` to clear the program, then
`LOAD"STAIRS"` and `LIST`. With two programs on a disk, you can
ask for the second by name without reading through the first.

A directory can also list a machine-language file. If you have a Disk
BASIC image with one you know, insert a working copy and check its name
with `DIR`. For a machine-language program called `DEMO.BIN`, use
`LOADM"DEMO"`. The `M` tells the loader to use the addresses in the file.
Check the program's instructions before issuing `EXEC`. You can follow a
specific load even without that disk. The test in
`crates/coco-core/tests/fdc/boot.rs` builds a disk in memory, types
`LOADM"TESTML"`, and checks the loaded bytes across a sector boundary.

### Where the disk controller plugs in

The floppy menu owes its existence to the cartridge in the CoCo 3.
To try another cartridge while keeping both starters, click **New** in
the manager, choose **Empty machine**, and click **Create**. Select the
new powered-off machine. Under **Devices**, open **Cartridge**, choose
**Cartridge ROM…**, and select a compatible auto-start ROM Pak image
you have permission to use. Start the machine. Look for the cartridge
program's opening screen and the cartridge filename in the status bar.

Compare **Devices** on this machine and the Disk BASIC starter. The
FD-502 occupies the very port where you put the program. That explains
why you had disk commands as soon as you switched on the starter, before
you had read a single sector from a floppy. Close the cartridge window
and choose **Shut down** when you're finished.

## Four Views of One Screen

Return to the CoCo 3 starter. Replace line 60 with `60 A$=A$+"*"` and
run the program with eight rows. Count the asterisks on the bottom step.
Now click **RGB** in the status bar and switch to **Composite monitor**.
Look at the color of the background and the spaces between the strokes
of each asterisk. Switch to **Color TV**, then **B&W TV**. On the TV
choices you can adjust **Scanlines**, **RF noise**, and **Overscan**.
Compare the three views in Figure 2-5 before moving any sliders. Then
move one slider at a time.

`TODO(screenshot): Capture the same eight-row asterisk staircase in the CoCo 3 VM on RGB monitor, Color TV, and B&W TV at equal scale with display labels visible. Arrange the three window crops side by side.`

*Figure 2-5. The last row has eight asterisks on all three displays.*

An RGB monitor takes separate red, green, and blue signals. The composite
monitor gets color and brightness together. Both TV sets get their signal
from that composite path, and the black-and-white set shows you the
brightness alone. Two colors that looked distinct on the RGB monitor can
be difficult to tell apart by brightness. Try `CLS 2` and `CLS 3` on
each set to compare large areas of color.

Return to **RGB monitor** and type `LIST`. The asterisk is still there
on line 60. The display menu switches the output you're looking at while
the CoCo keeps running. On the CoCo 2, open the same menu and look for
the missing choice. That computer has no RGB output. Leave the CoCo 2
at the prompt with its original program.

## Making More Machines

How would you start another CoCo 3 with a disk controller without disturbing
your two starters? Click **New**. The **New Machine** dialog in
Figure 2-6 starts with **Empty machine** selected. On a fresh installation
you also have four
*templates*, each a starting configuration you can use more than once.

`TODO(screenshot): Capture New Machine with Empty machine, both Disk BASIC templates, CoCo 3 DriveWire (HDB-DOS), NitrOS-9 EOU, its download offer, and Create visible.`

*Figure 2-6. The manager offers both a bare computer and ready-made configurations.*

**CoCo 2 Disk BASIC** and **CoCo 3 Disk BASIC** give you the two setups
you started with. You can make a third Disk BASIC machine, format its
blank disk, and leave the other two disks alone. Machines made from a
template get their own copies of the media stored with it.

**CoCo 3 DriveWire (HDB-DOS)** gives you a familiar BASIC prompt. When
HDB-DOS wants a sector, it can ask the built-in DriveWire server through
a pair of registers called the *Becker port*. If you're
following along with a DriveWire disk, choose this template, click
**Create**, and use the **DriveWire** tab to supply the disk image. The
server starts with its drives empty. Start the machine and try `DIR` on
the drive you filled. You can read a directory using the same three
letters you typed to start the floppy motor.

### Booting NitrOS-9

Select **NitrOS-9 EOU** in **New Machine**. If its images are missing,
click the download button beneath the entry first. Wait for the download
and verification to finish, select the available template, and click
**Create**. Give the manager time to copy the disks. Select the resulting
CoCo 3 and inspect **Devices**. You can trace the boot by following the two
filenames. The floppy in drive 0 gets the machine started. The virtual
hard disk (VHD) holds the system it will use.

Click **Start**. At the familiar BASIC prompt, type `DOS`
and press `Enter`. Watch the floppy and hard disk indicators as the boot
progresses. When you reach the NitrOS-9 shell, the command interpreter
taking your keystrokes has changed. Compare Figure 2-7 with Figure 2-3.
The same controls surround each screen.

`TODO(screenshot): Capture the CoCo 3 NitrOS-9 EOU VM after DOS has booted to the shell, with the prompt, boot floppy, and VHD readout visible.`

*Figure 2-7. NitrOS-9 Ease of Use has taken over from Disk BASIC.*

If `DOS` fails, first check which window received the command. Both
**CoCo 3 Disk BASIC** and **NitrOS-9 EOU** start with Disk BASIC. Check
the name of the boot disk in drive 0 and look for the VHD on the EOU machine.
The floppy you formatted for `STAIRS` holds only a BASIC program.

### Keeping a setup of your own

Imagine teaching a class where everyone needs the ten-line program on a
floppy. Create a machine from the CoCo 3 Disk BASIC template. Name it
`Classroom` and press `Enter`. Check **Devices** for its blank drive 0
disk. Click **Start** and check the window title before formatting that
fresh disk with `DSKINI0`. Choose **Insert Tape…**, mount `stairs.cas`,
rewind it, and type `CLOAD`. When `LIST` shows the staircase, type
`SAVE"STAIRS"`. Check `DIR`, eject the tape, and shut the machine down.
Right-click its **Powered Off** row, choose **Save as Template…**, enter
`Staircase lab` as the name, and click **Save**.

Click **New** again. Create a machine from **Staircase lab**, start it,
and type `DIR`. Find `STAIRS` again. Type `LOAD"STAIRS"` and change
line 60 to `60 A$=A$+"#"`. Save this version with `SAVE"EDIT"`. You should
now have two programs in the directory. Create another machine from the
same template. How many programs does `DIR` find this time? If each
student has a private copy, only `STAIRS` should appear.

Remember `tour.dsk`? You mounted that image for one session. A template
starts from the saved definition. It copies the disks, tapes, cartridge files, and DriveWire share folders used
from the machine's data folder. An absolute path to an image elsewhere
still leads each copy to the same file. Look at the path before relying
on separate copies. You can manage the templates themselves under
**Settings** in the **Templates** tab.

## How Much Do You Want to Keep?

Return to the CoCo 3 starter and type `RUN`. When it asks for the number
of rows, leave the question unanswered. You can recognize that question
when it reappears, even if the machine has spent a night switched off.

### Answer the same question twice

Widen the VM window until you can see the **State** selector, **Save**, and
**Load**. If they're grouped under **States**, open that menu. Choose an
empty slot and click **Save**. All VM windows share the five numbered slots.
Saving to **State 1** in the CoCo 2 window would overwrite
**State 1** from the CoCo 3. If every slot is in use, choose
**Save to File…** and pick a new filename instead.

Answer `3`. Wait for the three steps and `DONE`. Now click **Load** for the
same slot, or choose **Load from File…** and open the file you saved.
Where's the cursor? If you're back at the question, enter `7` without
typing `RUN`. Count the rows. BASIC went straight back to line 30,
ready to accept a different answer.

A *quick state* saves the processor, RAM, and the state of the devices.
That includes enough of BASIC's housekeeping to know what to do with
your answer. For disks and tapes it records file paths and checksums.

Suppose you save a state, format a floppy, and load that state again.
You get the old question back, along with a warning that the image
has changed. The floppy is still freshly formatted. Keep a separate
copy of any disk image you want to experiment on.

### Pause and suspend

If you launched CoCoVM with `cargo run -p coco-egui --features debug-ui`,
open **Debug** in the VM toolbar. Click **Pause** in the debugger and try
to catch the cursor halfway through a blink. The manager continues to say
**Running**. Click **Run** in the debugger to continue. The prebuilt
releases omit that window. You can do the same experiment
through the control server later by calling `set_running` with
`running` set to `false` to pause and `true` to continue.

Type `RUN` on the CoCo 3 and click **Suspend** on the VM toolbar when
BASIC asks you for the number of rows. The screen dims. Find **Suspended**
beside the preview in the manager. Close the dimmed VM window. The label
stays. Right-click its row and choose **Resume**.
Answer `5`. You can also leave the suspended window open and click
**Start** there to resume in place.

The numbered state you saved a moment ago is still available. Suspension
has a place of its own in the machine's data folder, `suspended.ccstate`.
CoCoVM writes that file before dimming the window. It removes the checkpoint
when you successfully resume. A quick state stays available for another
try at the same question.

### Close one computer or quit the application

Close the running CoCo 3 window again. The choice you made during the tape
experiment should now make sense. **Shut down** takes you back to a cold
start next time. **Suspend and close** lets you pick up at this particular
prompt. Click **Cancel** so you can try the same thing with two machines.

Close any extra VM windows with **Shut down**. Run the staircase again on
the CoCo 3 and leave it waiting for input. With both starters running, close
the manager window. On a Mac you can also use **Quit CoCoVM**. Find both
machines in **Quit CoCoVM?** (Figure 2-8). Each row
starts with **Suspend and close** selected. Choose **Shut down** for the
CoCo 2 and keep **Suspend and close** for the CoCo 3.

`TODO(screenshot): Capture Quit CoCoVM? with both starters listed, Suspend and close chosen for the CoCo 3, Shut down for the CoCo 2, and Cancel and Quit visible.`

*Figure 2-8. You can decide separately what happens to each running machine when you quit.*

Click **Cancel**. In the CoCo 3 window, click **Suspend** again and
compare your screen with Figure 2-9. Look for the question beneath the dimmed overlay. Close this VM window. It closes immediately
because you've already saved the machine at the question.

`TODO(screenshot): Capture the suspended CoCo 3 VM with the question visible under the dimmed overlay, the play symbol, Suspended label, and Start control.`

*Figure 2-9. A suspended machine can keep its window open.*

Quit again. This time choose **Shut down** for the CoCo 2 and click **Quit**.
If you see an error beside a machine, correct the problem and retry. On
relaunch, check the manager before clicking anything. You should have one
**Powered Off** row and one **Suspended** row. Resume the CoCo 3 and enter
`LIST`. There's an asterisk on line 60. The cassette in `stairs.cas` still
holds the earlier version with the `X`.

## Letting Someone Else Type

Create a fresh machine from **CoCo 3 Disk BASIC** for this exercise.
Before starting, name it `Lab` and press `Enter`. Check its slug
under **General**. Click **Start**, wait for `OK`, and check that `LIST` is
empty. Keep the VM window visible. You're going to ask Claude
Code to take the keyboard and report what appears on that particular
screen.

The *Model Context Protocol* (MCP) gives a client a way to ask a running
program which operations it offers and then call them by name. CoCoVM
listens on the loopback address of your computer while the application
is open. If you use Claude Code, run Listing 2-5 in a terminal in the
directory where you'll start your session. The name `cocovm` in the middle
is the name by which Claude Code will know the server.

```sh
claude mcp add --transport http cocovm http://127.0.0.1:6809/mcp
```
*Listing 2-5. Register the local CoCoVM endpoint with Claude Code (`README.md`, line 161).*

> **Warning:** By default any local program can write VM memory and
> mount host files. On a shared computer, set `control_token` in
> `config.toml` before you start CoCoVM. Then
> register the endpoint with the matching bearer header as shown in
> [Chapter 24, *Driving the Machine from Outside: The MCP Server*](ch24-the-mcp-server.md#sitting-beside-claude-code).
> Set the control port to `0` to turn the server off.

Start Claude Code in that directory. Give it the slug you wrote down.
Listing 2-6 shows an illustrative exchange, condensed to the calls and the
results to check. Substitute the slug you see for `lab`.
The program
multiplies two numbers so you can tell its answer from the echoed command.

```text
You: Use cocovm to find my running CoCo 3 named Lab. At its empty
     BASIC prompt, write a program to multiply 6 by 7. Run it and
     check the answer on the screen. Leave the other VMs alone.

Claude: list_vms {}
        → lab — Lab (running)
        enter_basic {"vm":"lab","new":true,"listing":"10 A=6*7\r\n20 PRINT A\r\n"}
        → Entered 2 line(s).
        type_text {"vm":"lab","text":"RUN\n"}
        wait_for_text {"vm":"lab","pattern":"42","timeout_fields":300}
        screen_text {"vm":"lab"}
        → 42
          OK
```
*Listing 2-6. An illustrative session using the BASIC program from `crates/coco-egui/src/control/enter_basic_test.rs`, line 318.*

The dispatcher in `crates/coco-egui/src/control/tools.rs` routes
`enter_basic` to `crates/coco-egui/src/control/enter_basic.rs`. With `new` set to
`true`, the tool types `NEW` before the first line. That's
why we picked an empty machine. Watch the two numbered lines arrive.
`enter_basic` checks the screen after each line. It can tell you about a
typing error that BASIC reports immediately. It takes `RUN` to find out
what the multiplication does. The newline after `RUN` presses `Enter`.
Waiting for `42` gives the machine time to answer.

Try a question for which the listing itself can fool you. Ask for a
program that prints the word `HELLO`. When the agent types
`10 PRINT "HELLO"`, the screen already contains `HELLO`. A search for that
word can succeed before the program runs. Ask the agent to run `CLS:RUN` and
read the screen again. The tape experiment had a similar trap.
You checked for an *empty* listing before trusting the tape.

## Where to Go from Here

Pick a question about something you did in the tour. You can follow the
answer into the source while you still have the example running.

| Question | Where to look |
| --- | --- |
| How does Cargo turn the workspace into an application? | [Chapter 27, *Building, Packaging, and Releasing*](ch27-building-packaging-and-releasing.md) |
| Who downloads the ROMs, creates the starters, and copies templates? | [Chapter 21, *The Virtual Machine Manager*](ch21-the-virtual-machine-manager.md#templates-and-a-safe-first-run) |
| How does pasted text reach the CoCo keyboard? | [Chapter 20, *The Frontend: Windows, Frames, and Real Time*](ch20-the-frontend.md#from-host-input-to-coco-pins) follows a host event. [Chapter 9, *The PIAs: Keyboard, Joysticks, and the Lines Between*](ch09-the-pias.md#seven-rows-eight-columns) shows what BASIC scans. |
| How does the CoCo keep time while it waits for a key? | [Chapter 8, *Keeping Time: Clocks, Scanlines, and Interrupts*](ch08-keeping-time.md) |
| Where do the CoCo 2 characters and the CoCo 3's narrow columns come from? | [Chapter 10, *The MC6847 VDG: Text, Semigraphics, and PMODE*](ch10-the-mc6847-vdg.md#a-byte-becomes-a-character) and [Chapter 11, *The GIME: CoCo 3 Graphics*](ch11-the-gime.md#native-text-and-its-attribute-byte) |
| Why do the asterisks look different on a TV? | [Chapter 12, *Through a Television: Composite Video, Artifacts, and Presentation*](ch12-through-a-television.md) |
| What moves the tape position during `CSAVE` and `CLOAD`? | [Chapter 15, *Cassettes*](ch15-cassettes.md) |
| What flashes the drive light when you type `DIR`? | [Chapter 16, *Floppy Disks: The WD1773 and the FD-502*](ch16-floppy-disks.md) follows the disk request. [Chapter 20](ch20-the-frontend.md#reading-the-status-bar) draws the icon. |
| What starts a cartridge program? | [Chapter 17, *Cartridges and the Multi-Pak Interface*](ch17-cartridges-and-the-multi-pak.md#how-a-rom-pak-starts) |
| Where does a DriveWire or virtual hard disk request go? | [Chapter 18, *Hard Disks and DriveWire*](ch18-hard-disks-and-drivewire.md) |
| How can a VM resume partway through `INPUT`? | [Chapter 22, *Save States*](ch22-save-states.md) |
| What can you inspect during a pause? | [Chapter 23, *The Debugger*](ch23-the-debugger.md) |
| How does `enter_basic` know to stop typing? | [Chapter 24](ch24-the-mcp-server.md#a-tool-built-from-tools) |

On Lab, type `LIST` and then `RUN` yourself. Compare your answer with the
agent's. Now try `PRINT 6*7` on the CoCo 3 starter. You get the same answer
without replacing the staircase in memory. Type `LIST` to check.

Leave one machine at the prompt. Between the click on **Start** and the
appearance of `OK`, the processor has fetched its first instruction, set
up the devices, and drawn a screen you can read. [Chapter 3, *The Shape of an Emulator*](ch03-the-shape-of-an-emulator.md)
follows that work through the Rust source.
