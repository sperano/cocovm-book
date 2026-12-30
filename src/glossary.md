# Glossary

Each link takes you to a chapter that shows how the term applies.

## A–C

| Term | Meaning | Chapter |
| --- | --- | --- |
| *Accumulator* | A register that holds operands and results. A and B together form the 16-bit D register. | [Chapter 4, *The MC6809 Programmer's Model*](ch04-the-mc6809-programmers-model.md) |
| *Active low* | Asserted at low voltage, as on the IRQ line. | [Chapter 8, *Keeping Time: Clocks, Scanlines, and Interrupts*](ch08-keeping-time.md) |
| *Address space* | All the addresses a CPU can issue. The MC6809 can reach `$0000` through `$FFFF`. | [Chapter 1, *Meet the Color Computer*](ch01-meet-the-color-computer.md) |
| *Addressing mode* | How an instruction finds its operand. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Aliasing* | Different waveforms yielding identical samples. A pulse can fall between samples. | [Chapter 13, *Making Noise: The DAC, the Beeper, and the Audio Pipeline*](ch13-making-noise.md) |
| *Allophone* | A speech fragment the SP0256 synthesizes on command. | [Chapter 14, *Sound Chips and Synthetic Speech*](ch14-sound-chips-and-synthetic-speech.md) |
| *Artifact color* | Color a TV decodes from fine brightness patterns near the color subcarrier frequency. | [Chapter 12, *Through a Television: Composite Video, Artifacts, and Presentation*](ch12-through-a-television.md) |
| *Audio time* | Time measured in samples at a given rate. | [Chapter 3, *The Shape of an Emulator*](ch03-the-shape-of-an-emulator.md) |
| *Bank switching* | Choosing which section of cartridge ROM occupies a fixed address window. | [Chapter 17, *Cartridges and the Multi-Pak Interface*](ch17-cartridges-and-the-multi-pak.md) |
| *BASIC* | The interpreter in ROM that runs the programs you type at the prompt. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Becker port* | DriveWire status at `$FF41` and data at `$FF42`. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Bit-banger* | A serial port where software times each bit. | [Chapter 19, *Printers, Serial Ports, and the Clock*](ch19-printers-serial-ports-and-the-clock.md) |
| *Block, MMU* | An 8K stretch of physical RAM. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Boot test* | A test that runs firmware and checks for a result such as the BASIC prompt. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Breakpoint* | An address where execution stops before the instruction runs. | [Chapter 23, *The Debugger*](ch23-the-debugger.md) |
| *Bus* | Shared lines that carry addresses, data, and control signals. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Cartridge* | A plug-in board that can supply ROM, I/O devices, or both. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Cassette block* | Tape data with a type, length, payload, and checksum. | [Chapter 15, *Cassettes*](ch15-cassettes.md) |
| *CC* | Condition-code register. It holds arithmetic flags, interrupt masks, and the interrupt frame size flag. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Chroma (chrominance)* | Color information. Phase gives hue and amplitude gives saturation. | [Chapter 12](ch12-through-a-television.md) |
| *CoCo* | Short for Color Computer. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Color burst* | The receiver's phase reference at the start of each video line. | [Chapter 12](ch12-through-a-television.md) |
| *Color graphics* | MC6847 modes with two bits per pixel and four colors. | [Chapter 10, *The MC6847 VDG: Text, Semigraphics, and PMODE*](ch10-the-mc6847-vdg.md) |
| *Comparator* | A circuit that compares the joystick voltage with the voltage you set on the DAC. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Composite video* | Brightness, color, and sync carried together on one wire. | [Chapter 12](ch12-through-a-television.md) |
| *Configuration and data* | Configuration holds editable machine definitions. Data holds media, thumbnails, and suspended sessions. | [Chapter 21, *The Virtual Machine Manager*](ch21-the-virtual-machine-manager.md) |
| *Conformance suite* | Instruction cases with known inputs and expected results, including cycle counts. | [Chapter 6, *Trusting the CPU*](ch06-trusting-the-cpu.md) |
| *Core time* | Emulated time measured in CPU cycles, scanlines, and fields. | [Chapter 3](ch03-the-shape-of-an-emulator.md) |
| *CPU* | Central processing unit. The MC6809E executes the CoCo's instructions. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Crate* | A Rust compilation unit such as `coco-core`. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Cycle* | One tick of the CPU clock. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Cycle-counted* | The emulator tracks how many clock cycles each instruction takes. | [Chapter 1](ch01-meet-the-color-computer.md) |

## D–G

| Term | Meaning | Chapter |
| --- | --- | --- |
| *DAC* | Digital-to-analog converter. Six bits from PIA1 select one of 64 output levels. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Data direction register (DDR)* | Each bit sets one PIA pin to input (0) or output (1). | [Chapter 9, *The PIAs: Keyboard, Joysticks, and the Lines Between*](ch09-the-pias.md) |
| *Deferred action* | An MCP request that can span several updates, such as typing a line. | [Chapter 24, *Driving the Machine from Outside: The MCP Server*](ch24-the-mcp-server.md) |
| *Direct addressing* | DP supplies the high address byte. With DP at `$04`, `$20` selects `$0420`. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Direct page* | The 256 bytes you can reach with direct addressing. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Disassembler* | A decoder that turns machine instructions into assembly text. | [Chapter 5, *Building the CPU Core*](ch05-building-the-cpu-core.md) |
| *Dispatch* | Selecting the code that executes a decoded instruction. | [Chapter 5](ch05-building-the-cpu-core.md) |
| *DP* | Direct-page register. It selects the page for direct addressing. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *DriveWire* | A protocol for requesting sectors and other services from a server. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *`DRQ*` | The floppy controller's request to transfer one byte. | [Chapter 16, *Floppy Disks: The WD1773 and the FD-502*](ch16-floppy-disks.md) |
| *Effective address* | The address an instruction computes for its operand. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Exerciser* | A program that runs instruction combinations and checks its own results. | [Chapter 6](ch06-trusting-the-cpu.md) |
| *Extended addressing* | The instruction gives the full 16-bit address, high byte first. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Feature, Cargo* | A compile-time switch such as `debug-ui`. | [Chapter 27, *Building, Packaging, and Releasing*](ch27-building-packaging-and-releasing.md) |
| *Field* | One vertical pass of the beam, including retrace. NTSC gives about 60 per second. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Field debt* | The fields due for elapsed host time. A fractional field carries into the next update. | [Chapter 8](ch08-keeping-time.md) |
| *Field-latched* | Held for a field. A new GIME video base takes effect at the next field boundary. | [Chapter 8](ch08-keeping-time.md) |
| *FIRQ* | Fast interrupt request. The CPU normally saves only the condition codes and program counter. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Frame, desktop* | One desktop update. It can span zero, one, or several CoCo fields. | [Chapter 20, *The Frontend: Windows, Frames, and Real Time*](ch20-the-frontend.md) |
| *Framebuffer* | The array of pixels the core produces for display. | [Chapter 3](ch03-the-shape-of-an-emulator.md) |
| *Full frame* | The twelve bytes the CPU stacks for IRQ. The E flag tells `RTI` to restore all registers. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *GIME* | Graphics Interrupt Memory Enhancement. The CoCo 3 chip that replaces the SAM and VDG. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Grid quantization* | Placing a sound transition on the first sample boundary at or after its timestamp. | [Chapter 13](ch13-making-noise.md) |

## H–M

| Term | Meaning | Chapter |
| --- | --- | --- |
| *Halo* | Border pixels the artifact decoder uses beyond the picture edge. | [Chapter 12](ch12-through-a-television.md) |
| `HALT*` | An active-low signal that stops the CPU while devices keep running. | [Chapter 8](ch08-keeping-time.md) |
| *HDB-DOS* | A Disk BASIC extension that can fetch sectors through DriveWire. | [Chapter 2, *A Tour of CoCoVM*](ch02-a-tour-of-cocovm.md) |
| *Headless* | Running the core without a display window. | [Chapter 3](ch03-the-shape-of-an-emulator.md) |
| *Host time* | Elapsed time on the computer running CoCoVM. | [Chapter 3](ch03-the-shape-of-an-emulator.md) |
| *Host, build* | The computer doing the compiling. | [Chapter 27](ch27-building-packaging-and-releasing.md) |
| *Host, emulation* | The computer running the emulator. The CoCo it models is the guest. | [Chapter 3](ch03-the-shape-of-an-emulator.md) |
| *Immediate action* | An MCP request the frontend completes in one update. | [Chapter 24](ch24-the-mcp-server.md) |
| *Immediate addressing* | The instruction supplies the value. `LDA #$20` loads `$20`. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Immediate viewport* | A VM window drawn during the manager's update. | [Chapter 20](ch20-the-frontend.md) |
| *Indexed addressing* | The operand address uses a register. `LDA 5,X` reads five bytes past X. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Inherent addressing* | The opcode implies the operands. `MUL` multiplies A by B. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Instruction-level* | You can inspect the machine after each complete instruction. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Interrupt frame* | The register values an interrupt saves on the stack. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *`INTRQ*` | The floppy controller's interrupt output at command completion. | [Chapter 16](ch16-floppy-disks.md) |
| *IRQ* | Interrupt request. The I bit masks this input. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Keyboard matrix* | Switches in rows and columns. A keypress connects two wires. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Leader* | Repeated `$55` bytes that help the tape reader synchronize. | [Chapter 15](ch15-cassettes.md) |
| *Line-live* | A setting that can change between scanlines, such as the GIME border color. | [Chapter 11, *The GIME: CoCo 3 Graphics*](ch11-the-gime.md) |
| *Logical address* | The address the CPU issues before any translation. | [Chapter 7, *The Address Space: SAM and the GIME MMU*](ch07-the-address-space.md) |
| *Luma (luminance)* | The part of the signal a monochrome set displays. | [Chapter 12](ch12-through-a-television.md) |
| *Machine* | A saved choice of model, RAM, ROMs, and peripherals. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Mark* | The idle high level on the serial printer line. | [Chapter 19](ch19-printers-serial-ports-and-the-clock.md) |
| *Matrix, release* | Build combinations that the release workflow runs as separate jobs. | [Chapter 27](ch27-building-packaging-and-releasing.md) |
| *MCP* | Model Context Protocol. It lets a client ask CoCoVM to type or inspect memory. | [Chapter 2](ch02-a-tour-of-cocovm.md) |
| *Memory-mapped I/O* | Device access by address. A store to `$FF20` reaches PIA1. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *MMU* | Memory management unit. It maps CPU windows to RAM blocks. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Multi-Pak Interface (MPI)* | Four cartridge slots with independent ROM and I/O selectors. | [Chapter 17](ch17-cartridges-and-the-multi-pak.md) |

## N–R

| Term | Meaning | Chapter |
| --- | --- | --- |
| *Named object* | A file you open by name through DriveWire and access by sector. | [Chapter 18, *Hard Disks and DriveWire*](ch18-hard-disks-and-drivewire.md) |
| *`NMI*` | Non-maskable interrupt. Once armed, it bypasses both CPU interrupt masks. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Opcode* | The part of an instruction that specifies the operation. A prefix selects another opcode page. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Open bus* | A read with no device driving the bus. CoCoVM usually returns `$FF`. | [Chapter 7](ch07-the-address-space.md) |
| *Palette* | A set of available colors. The VDG offers fixed sets. You can program the GIME palette. | [Chapter 10](ch10-the-mc6847-vdg.md) |
| *PC* | Program counter. It points to the next instruction byte to fetch. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| `peek` | Inspection without side effects. Looking at a PIA port leaves interrupts pending. | [Chapter 23](ch23-the-debugger.md) |
| *Physical address* | A byte's location in installed memory after translation. | [Chapter 7](ch07-the-address-space.md) |
| *PIA* | Peripheral interface adapter. Each MC6821 provides two programmable ports. | [Chapter 1](ch01-meet-the-color-computer.md) |
| `PMODE` | A BASIC command that selects a graphics mode and starting page. | [Chapter 10](ch10-the-mc6847-vdg.md) |
| *Positional input* | Mapping by key location. The key in the same position as the CoCo's `2` presses it regardless of the host legend. | [Chapter 9](ch09-the-pias.md) |
| *Postbyte* | A byte after the opcode that specifies details such as the index register. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Prefix* | A byte such as `$10` or `$11` that selects another opcode page. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Programmer's model* | The registers and rules a machine-language program can see. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *PSG* | Programmable sound generator. Its counters sustain a tone between CPU writes. | [Chapter 14](ch14-sound-chips-and-synthetic-speech.md) |
| *Quick state* | A checkpoint you can reload repeatedly from a shared slot. | [Chapter 2](ch02-a-tour-of-cocovm.md) |
| *RAM* | Random-access memory. It holds the BASIC program you type. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Register* | A named storage location inside the processor, such as accumulator A. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Relative addressing* | A signed offset from PC after the CPU fetches the displacement. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Reset vector* | The starting address the CPU reads from `$FFFE` and `$FFFF`. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Resolution graphics* | MC6847 modes with one bit per pixel, eight pixels per byte. | [Chapter 10](ch10-the-mc6847-vdg.md) |
| *ROM* | Read-only memory. It keeps BASIC available across power cycles. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *ROM overlay* | ROM that answers reads in a range of addresses also occupied by RAM. | [Chapter 7](ch07-the-address-space.md) |

## S–W

| Term | Meaning | Chapter |
| --- | --- | --- |
| *SAM* | Synchronous Address Multiplexer. The MC6883 selects memory and supplies CPU clocks and video addresses. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Save state (snapshot)* | The CPU, RAM, device, and timing information needed to resume execution. | [Chapter 3](ch03-the-shape-of-an-emulator.md) |
| *Scanline* | One horizontal sweep of the beam, including retrace. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Scanline-stepped* | The emulator runs whole instructions against a cycle budget for each scanline. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Seam* | Where a GIME fetch wraps from byte 255 to byte 0 of a row. | [Chapter 11](ch11-the-gime.md) |
| *Sector* | A numbered unit of disk data. A standard Disk BASIC sector holds 256 bytes. | [Chapter 16](ch16-floppy-disks.md) |
| *Semigraphics* | Characters made of colored blocks. SG4 divides a cell into quarters. | [Chapter 10](ch10-the-mc6847-vdg.md) |
| *Short frame* | The three bytes normally saved for FIRQ, one for CC and two for PC. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Slot, MMU* | One of eight 8K windows in the CPU address space. Two slots can share a block. | [Chapter 7](ch07-the-address-space.md) |
| *Slow-clock cycle* | One normal-speed tick, worth two CPU cycles at double speed. | [Chapter 9](ch09-the-pias.md) |
| *Slug* | The machine's filename without the `.toml` extension. | [Chapter 21](ch21-the-virtual-machine-manager.md) |
| *Snapshot file* | A `.ccstate` file that stores a checkpoint and names the ROMs and media you need to resume. | [Chapter 22, *Save States*](ch22-save-states.md) |
| *Stack* | Last-in, first-out storage. S points to the system stack, U to the user stack. | [Chapter 4](ch04-the-mc6809-programmers-model.md) |
| *Subcarrier* | The wave that carries color, about 3.58 MHz on NTSC. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Suspend* | Save a VM's place. A successful resume consumes the checkpoint. | [Chapter 2](ch02-a-tour-of-cocovm.md) |
| *Symbolic input* | Mapping by character. CoCoVM finds the keys that produce your symbol. | [Chapter 9](ch09-the-pias.md) |
| *Sync byte* | The `$3C` byte that announces the start of a cassette block. | [Chapter 15](ch15-cassettes.md) |
| *Target, build* | The system where the compiled program will run. | [Chapter 27](ch27-building-packaging-and-releasing.md) |
| *Template* | A reusable machine definition you can copy to start a new machine. | [Chapter 2](ch02-a-tour-of-cocovm.md) |
| *Throughput* | Work completed per second. The unpaced benchmark counts emulated fields. | [Chapter 26, *Performance*](ch26-performance.md) |
| *Trace* | A record of execution in order. Comparing two traces reveals the first difference. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *UART* | Universal asynchronous receiver/transmitter. It handles serial framing and bit timing in hardware. | [Chapter 19](ch19-printers-serial-ports-and-the-clock.md) |
| *Underrun* | The audio device needs more samples than the queue holds. | [Chapter 13](ch13-making-noise.md) |
| *VDG* | Video Display Generator. The MC6847 turns RAM bytes into characters or pixels. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Verification pyramid* | A hierarchy of checks from focused unit tests to measurements on hardware. | [Chapter 25, *Verifying Against Reality*](ch25-verifying-against-reality.md) |
| *Virtual hard disk (VHD)* | An interface that transfers sectors between a disk image and guest memory. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *VM* | Virtual machine. Each running instance has its own CPU and memory. | [Chapter 1](ch01-meet-the-color-computer.md) |
| *Watchpoint* | A debugger stop after an instruction reads or writes a watched logical address. | [Chapter 23](ch23-the-debugger.md) |
| *Wired-OR* | Several sources share a request. In CoCoVM, IRQ stays asserted if you clear PIA0 while the GIME still requests service. | [Chapter 8](ch08-keeping-time.md) |
