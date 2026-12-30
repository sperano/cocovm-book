# Building the CPU Core

The screen looks right and BASIC accepts a line. Then a game hangs.
Suppose the first bad instruction was `STA ,X+`. Did the store use the
old value of X? Did it advance X by one? How many cycles did it take?

To build a CPU core you need a way to answer each question separately.
Follow the store through CoCoVM's `mc6809` crate. You can watch the
dispatcher choose the operation, the address decoder update X, and the
bus receive the write. The same helpers serve a whole family of opcodes.
Once you know where to look, you can check every member of that family
against the same rule.

## Drawing the Boundary

The core sees the machine through two operations: read a byte and write a byte.
The `Bus` trait deliberately gives `read` a mutable receiver. A read from RAM
may be passive, but a read from a PIA or GIME register can clear a status flag.
Treating reads as pure would hide a real hardware effect from Rust's type
system and invite the debugger or disassembler to change the machine by
accident.

```rust,ignore
/// The CPU's view of the outside world.
///
/// `read` takes `&mut self` deliberately: reads can have side effects (PIA flags,
/// GIME status registers clear-on-read). See `DESIGN.md` §2a.
pub trait Bus {
    fn read(&mut self, addr: u16) -> u8;
    fn write(&mut self, addr: u16, val: u8);

    /// Big-endian 16-bit read (6809 is big-endian).
    fn read_u16(&mut self, addr: u16) -> u16 {
        let hi = self.read(addr) as u16;
        let lo = self.read(addr.wrapping_add(1)) as u16;
        (hi << 8) | lo
    }

    // ...
}
```
*Listing 5-1. The two byte operations and the default word read (`crates/mc6809/src/lib.rs`, lines 29–49, excerpted).*

That interface is generic rather than a trait object stored inside `MC6809`.
The caller passes `&mut impl Bus` to `step`, `reset`, and each external
interrupt method. The CPU therefore owns registers and execution state while
the surrounding machine owns memory and devices. Tests can substitute
`FlatBus`, a boxed 64 KiB byte array, or a recording bus that logs access
order. The production CoCo bus can decode the same address differently as the
SAM or GIME changes mappings. None of those choices leaks into the core.

The crate is dependency-light. Its only normal dependency is optional `serde`;
enabling the feature derives serialization for state that a save state needs.
It forbids unsafe Rust at the crate root. These are not decorative constraints.
A reusable core becomes easier to embed, fuzz, and test when its default build
does not pull in an application framework and when every memory access means an
emulated bus access rather than an unchecked host pointer.

The public control surface is correspondingly small. `reset` loads PC from
`$FFFE`, masks IRQ and FIRQ, clears the cycle counter, and disarms NMI. `step`
executes one instruction or one idle cycle. `irq`, `firq`, and `nmi` deliver
external lines. `load_s` is public because loading the system stack has a
hardware consequence beyond changing a field: it arms NMI recognition. The
register fields remain visible for the debugger and machine integration, but a
program action that writes S must pass through that method.

This boundary gives us a useful rule for designing another core: model the
smallest interface the processor pins can observe, then keep machine policy on
the other side. A CPU should not know whether `$FF90` is a GIME register. It
should know that an extended store performs a write there at the correct point
in the instruction.

## One Authoritative Dispatch

`step` begins with the stopped states. `SYNC` and `CWAI` do not fetch opcodes;
each call burns one idle cycle until an interrupt method changes the state.
When the CPU is running, `fetch_u8` reads PC and increments it with wrapping
arithmetic. A single `match` then owns the base opcode map.

![The path through `MC6809::step` from state check to an opcode family.](images/fig-05-01-step-flow.svg)
*Figure 5-1. The path through `MC6809::step` from state check to an opcode family.*

```rust,ignore
pub fn step(&mut self, bus: &mut impl Bus) -> u32 {
    if self.state != State::Running {
        // Halted by SYNC/CWAI: burn an idle cycle until an interrupt resumes execution.
        self.cycles += 1;
        return 1;
    }
    let opcode = self.fetch_u8(bus);
    let cycles = match opcode {
        0x12 => 2, // NOP

        // ---- Branches: offset is relative to the PC after the operand is fetched ----
        0x20..=0x2F => {
            let offset = self.fetch_u8(bus) as i8 as i16 as u16;
            if self.branch_taken(opcode) {
                self.pc = self.pc.wrapping_add(offset);
            }
            3
        }
        // ...
        _ => 2, // illegal opcode: 2-cycle NOP
    };
    self.cycles += cycles as u64;
    cycles
}
```
*Listing 5-2. The outer shape of instruction execution (`crates/mc6809/src/exec.rs`, lines 12–31 and 88–92).*

The match delegates contiguous families to functions such as
`exec_control_transfer`, `exec_alu8`, `exec_indexed`, `exec_logic8`,
`exec_16bit`, and `exec_rmw`. Grouping by behavior is more useful than making
one function per opcode: every indexed ALU instruction needs the same
postbyte decoder, and every RMW form needs the same low-nibble operation. The
dispatcher still lists each accepted opcode, so there is one place to answer
whether a byte is implemented and which family owns it.

Ordering matters inside this otherwise declarative-looking map. Direct,
indexed, and extended `JMP` are `$0E`, `$6E`, and `$7E`. Those bytes also fall
inside the broad RMW ranges `$00..$0F`, `$60..$6F`, and `$70..$7F`.
The explicit jump arm must appear before the RMW arm. Rust diagnoses an
unreachable pattern if a later exact arm is swallowed, but putting control
transfer first also documents the processor's irregular decode.

The fallback treats an undecoded illegal opcode as a two-cycle NOP. That is an
emulator policy, not a promise that every physical MC6809 revision behaves so.
The disassembler must follow the same policy or it may lose its place
at the next byte.

### Prefix pages

The base page uses `$10` and `$11` as prefixes. `step` consumes the prefix and
calls `exec_page10` or `exec_page11`; each fetches a second opcode and returns
the complete instruction cost. Page 10 contains long conditional branches,
16-bit operations involving D, Y, and S, plus `SWI2`. Page 11 contains compares
for U and S plus `SWI3`.

The extra fetch generally adds one cycle relative to the corresponding
base-page form. For example, immediate `CMPX` costs four cycles while
`$10 $8C`, immediate `CMPY`, costs five. Long conditional branches expose a
second timing wrinkle: page 10 returns five cycles when a branch is not taken
and six when it is. The decision and its cost live together in the dispatch
arm, where a reader cannot update one without seeing the other.

Prefix handling is intentionally shallow. There is no persistent “page” field
in the CPU. A prefix changes the interpretation of one following byte, then
execution resumes on the base page. Modeling it as nested dispatch matches
that lifetime and prevents state from leaking across instructions after an
error or interrupt.

## Effective Addresses as a Separate Computation

An instruction family should not have to know how every indexed postbyte
works. It asks `ea_indexed` for an address and an extra cycle count, reads or
writes through the bus, and adds the family's base cost. Separating address
formation from the operation prevents dozens of opcode arms from growing
their own subtly different versions of auto-increment and PC-relative math.

![How `ea_indexed` separates the five-bit and full postbyte forms.](images/fig-05-02-indexed-flow.svg)
*Figure 5-2. How `ea_indexed` separates the five-bit and full postbyte forms.*

The first split is bit 7. When it is clear, bits 5 and 6 choose X, Y, U, or S,
and the low five bits are a signed offset from -16 through +15. That compact
form always costs one extra cycle and cannot request indirection. When bit 7 is
set, the low nibble selects a submode and bit 4 requests an indirect pointer
read.

```rust,ignore
fn ea_indexed_full(&mut self, bus: &mut impl Bus, pb: u8) -> (u16, u32) {
    use postbyte::*;
    let sel = pb >> REG_SHIFT;
    let indirect = pb & INDIRECT != 0;
    let (mut ea, mut extra) = self.ea_indexed_submode(bus, sel, pb & MODE_MASK);

    if indirect {
        ea = bus.read_u16(ea);
        extra += INDIRECT_CYCLES;
    }
    (ea, extra)
}
```
*Listing 5-3. Applying indirection after indexed submode dispatch (`crates/mc6809/src/addressing.rs`, lines 79–90).*

Try the store from the opening, `STA ,X+`. Opcode `$A7` takes you to
`exec_indexed` in `crates/mc6809/src/exec/exec_data.rs`. Its postbyte is
`$80`. Start with X at `$2000`. The `,R+` arm in `ea_indexed_submode` saves
`$2000`, sets X to `$2001`, and returns the saved address with two extra
cycles. Bit 4 is clear, so Listing 5-3 skips the pointer read. The store
writes A to `$2000`, updates the flags, and returns six cycles, four for
the store and two for the update.

The submode match preserves ordering that software can observe. `,R+` returns
the old register and then increments it. `,-R` decrements first and returns the
new value. An 8-bit PC-relative form fetches its displacement before adding it
to `self.pc`, so the base is the following instruction. A 16-bit displacement
uses wrapping addition; address arithmetic on this processor does not stop at
the end of the host integer range.

Register writeback also carries a hidden responsibility. `set_index_reg`
writes X, Y, and U directly, but routes S through `load_s`. Thus `,S+`, `,--S`,
and the other auto-update forms count as program loads of S and arm NMI. It
would be easy to miss this if indexed decoding assigned to a public `s` field
directly.

Reserved full-form submodes fall back to the selected register with no extra
cycles. The common path can also apply indirection to one-byte auto-update
encodings that comments identify as non-indirectable on real silicon. This is
defensive behavior for undefined encodings, not verified hardware behavior.
The core's tests establish documented modes and costs; software should not use
the reserved cases as a compatibility contract.

> **Tip:** Return timing beside an effective address. If the address helper
> mutates a global cycle counter, the caller can accidentally add the base cost
> twice or forget which part of the instruction contributed it.

## Let the Encoding Choose the Operation

The MC6809's RMW groups are regular enough that the opcode's high nibble says
where the operand lives while the low nibble says what happens to it. CoCoVM
uses that fact twice. `exec_rmw` obtains an accumulator or memory operand and
handles writeback; `rmw_apply` maps the low nibble to an ALU primitive and
updates condition codes.

The table includes incompletely decoded opcodes observed on hardware. Nibble
`$1` aliases NEG, `$2` is XNC (NEG when C is clear, COM when C is set), `$5`
aliases LSR, `$B` is XDEC, and `$E` is XCLR for the accumulator forms. Memory
opcodes ending in `$E` are `JMP`, which is why the dispatch order discussed
earlier is not optional.

```rust,ignore
pub(crate) fn rmw_apply(&mut self, op_nibble: u8, m: u8) -> u8 {
    match op_nibble {
        0x0 => self.sub8(0, m, 0), // NEG is 0 - m
        0x1 => self.sub8(0, m, 0), // undocumented NEG alias
        0x2 => {
            if self.cc & cc::CARRY != 0 {
                self.com8(m)
            } else {
                self.sub8(0, m, 0)
            }
        } // undocumented XNC: NEG if C clear, COM if C set
        0x3 => self.com8(m),
        0x4 => self.lsr8(m),
        0x5 => self.lsr8(m), // undocumented LSR alias
        // ...
        0xA => self.dec8(m),
        0xB => self.xdec8(m), // undocumented XDEC
        // ...
        0xF => self.clr8(),
        _ => m, // reserved nibble
    }
}
```
*Listing 5-4. The RMW low-nibble operation table (`crates/mc6809/src/alu.rs`, lines 163–187 and 197–200).*

A table like this is safer than scattering undocumented aliases through five
addressing-mode arms. NEG and its alias share the same subtraction helper, so
their N, Z, V, and C results cannot drift apart. XDEC is the exception because
it changes carry based on the original operand before performing normal DEC.
The comment identifies the measured 6809 Decoder work behind these aliases;
the book does not infer undocumented behavior from opcode symmetry.

The bus still matters. A memory RMW instruction must read the operand and then
write the result in order. Tests use a recording bus to assert not only the
value and flags but also the ordered address trace. That catches an
implementation which computes the right final byte by reaching around the bus
or performs an extra read from a side-effecting device register.

`TST` is another useful boundary case. It runs the flag operation but does not
write the unchanged input back. On RAM, an unnecessary write might be
invisible. On an I/O register, it can acknowledge an interrupt or trigger a
device. Correct CPU emulation is therefore about transactions as well as final
register values.

## Transfers and Two Stacks

`TFR` and `EXG` look like short register assignments until their operands have
different widths. A postbyte names source and destination with four-bit codes.
For `TFR`, a 16-to-8 transfer keeps the low byte. A or B transferred to a
16-bit register gains `$FF` as its high byte. CC or DP transferred to a 16-bit
register duplicates the byte into both halves. Tests pin these rules with
specific postbytes rather than assuming a generic sign extension.

`EXG` adds overlap. The core reads both operands before writing either. It then
writes the second-named register first and the first-named register second.
That order matters for `EXG A,D`, because A is also D's high byte. Reading both
values up front models a simultaneous exchange; the deliberate write order
reproduces the overlap result instead of letting the first assignment corrupt
the value needed by the second.

The stack instructions have a similar need for explicit order. Both S and U
grow toward lower addresses. A mask byte selects registers, and bit `$40`
means the *other* stack pointer: U for an S-stack instruction, S for a U-stack
instruction. Pushing proceeds PC, other stack pointer, Y, X, DP, B, A, CC.
Pulling reverses that order.

![The byte and register order of PSH and PUL transfers](images/fig-05-03-stack-order.svg)
*Figure 5-3. The byte and register order of PSH and PUL transfers.*

```rust,ignore
pub(crate) fn push16_s(&mut self, bus: &mut impl Bus, val: u16) {
    self.s = self.s.wrapping_sub(2);
    bus.write_u16(self.s, val);
}

pub(crate) fn pull16_s(&mut self, bus: &mut impl Bus) -> u16 {
    let v = bus.read_u16(self.s);
    self.s = self.s.wrapping_add(2);
    v
}
```
*Listing 5-5. Big-endian 16-bit transfers on the S stack (`crates/mc6809/src/stack.rs`, lines 8–20).*

The predecrement in `push16_s` reserves both bytes, then `write_u16` stores the
high byte at the lower address and the low byte above it. The general `psh`
helper performs individual byte writes in hardware order: for a 16-bit value,
it pushes the low byte and then the high byte as the pointer moves downward.
The final memory layout is still big-endian when read upward from the new stack
pointer.

Timing follows the transfer mask rather than a separate 256-entry table.
`PSH` and `PUL` start at five cycles and add one per byte transferred. A alone
therefore costs six cycles, X costs seven, and a full 12-byte frame costs 17.
The same helper returns the computed cost to the opcode dispatcher.

When `PULU` selects S, it routes the reconstructed word through `load_s`,
arming NMI. Ordinary S-stack movement inside `PSHS`, `PULS`, subroutine calls,
returns, and interrupt frames does not arm it. The distinction is between a
program loading the stack pointer and the processor using the stack it already
has.

## Interrupts Through One Door

External NMI, IRQ, and FIRQ differ in masks and frame size, but they converge
on one state transition. `nmi` first checks whether recognition is armed.
`irq` checks I; `firq` checks F. An accepted line calls `take_interrupt`, which
chooses a cycle cost from the current execution state, then calls
`enter_interrupt` to stack, mask, load the vector, and resume running.

![The common delivery path for NMI, IRQ, and FIRQ](images/fig-05-04-interrupt-flow.svg)
*Figure 5-4. The common delivery path for NMI, IRQ, and FIRQ.*

```rust,ignore
fn enter_interrupt(
    &mut self,
    bus: &mut impl Bus,
    vector: u16,
    set_i: bool,
    set_f: bool,
    entire: bool,
) {
    if self.state != State::Waiting {
        if entire {
            self.cc |= cc::ENTIRE;
            self.psh(bus, FULL_FRAME_MASK, true);
        } else {
            self.cc &= !cc::ENTIRE;
            self.psh(bus, PC_CC_MASK, true);
        }
    }
    if set_i {
        self.cc |= cc::IRQ_MASK;
    }
    if set_f {
        self.cc |= cc::FIRQ_MASK;
    }
    self.pc = bus.read_u16(vector);
    self.state = State::Running;
}
```
*Listing 5-6. The shared interrupt state transition (`crates/mc6809/src/lib.rs`, lines 288–313).*

IRQ and NMI request an entire frame. The helper sets E in the CC value before
pushing all registers. FIRQ clears E and pushes only PC and CC using
`PC_CC_MASK`. Later, `RTI` pulls CC first and examines the restored E bit to
choose between the remaining full frame and PC alone. The frame describes
itself.

The `state != Waiting` guard is the key to `CWAI`. That instruction masks CC,
sets E, pushes the full frame, and enters `Waiting`. When an unmasked interrupt
arrives, the frame already exists, so delivery must not push it again. The
common path sets masks, loads the vector, and changes the state. Its four-cycle
wake cost combines with the 16 cycles already charged by `CWAI` for the
documented total of 20.

`SYNC` has different semantics. It waits for any interrupt line, including a
masked one. If IRQ or FIRQ is masked, `wake_sync` changes the state to Running
and charges one escape cycle but reports that no interrupt was serviced. If
the line is unmasked, normal entry follows after that escape cycle. This is why
mask checks cannot merely return early: they must first consider the stopped
state.

NMI has its own gate. Reset clears `nmi_armed`; `nmi` returns without changing
state or cycles until program execution loads S. The MC6809 programming-manual
rule is cited in the core's comments. CoCoVM funnels LDS, LEAS, transfers or
exchanges into S, `PULU S`, and indexed S writeback through `load_s`. Internal
stack arithmetic deliberately bypasses it. A single boolean captures the rule,
but correctness depends on finding every semantic load path.

### Charging time at the same boundary

`step` adds the returned instruction cost to the cumulative `cycles` field.
External interrupt methods add their entry costs because they occur between
instructions. A running full interrupt costs 19 cycles; a running FIRQ costs
10. Waking an already-stacked `CWAI` costs four. Leaving `SYNC` adds one before
the normal full or fast entry. A halted call to `step` costs one idle cycle.

These numbers are named constants in `lib.rs`. Comments trace the `CWAI` and
`SYNC` breakdowns to MAME's `base6x09.lst`; tests assert the totals and that an
ignored interrupt adds nothing. Per-opcode constants remain beside the code
that performs each instruction. This split matches the two callers: execution
charges instructions, while asynchronous delivery charges interrupt entry.

Cycle counting here is instruction-granular, not a model of every internal E
and Q phase. That is enough for the surrounding emulator to advance devices by
the amount of processor time consumed. The important invariant is conservation:
every path returns or directly charges a cost once, including illegal opcodes,
halted states, taken long branches, indirect addressing, and interrupt wakes.

## The Disassembler as a Mirror

A debugger cannot reuse `step` to decode an instruction: execution changes
registers and may touch side-effecting addresses. You supply CoCoVM's disassembler
with a closure that reads one byte at a time. A small `Reader` owns a cursor and
length. Tables map opcodes to a mnemonic and rendering mode; shared rendering
logic consumes exactly the bytes that mode requires.

```rust,ignore
pub fn disassemble(read: &mut impl FnMut(u16) -> u8, pc: u16) -> Insn {
    let mut r = Reader {
        read,
        cur: pc,
        len: 0,
    };
    let opcode = r.u8();
    let (mnemonic, operand) = decode_base(&mut r, opcode);
    Insn {
        len: r.len,
        mnemonic,
        operand,
    }
}
```
*Listing 5-7. A byte reader drives static disassembly (`crates/mc6809/src/disasm.rs`, lines 43–56).*

Suppose your program counter points into an I/O page. Decoding an opcode
there with an ordinary bus read could acknowledge an interrupt. The
debugger in `crates/coco-egui/src/debugger/disasm.rs` supplies a closure
that calls `SystemBus::peek` to leave those flags alone. The decoder
requests only the opcode and operand bytes it needs. For an indirect
operand it shows the addressing mode without following the pointer.

An undecoded opcode prints as `???`. Check how many bytes it consumes.
If the disassembler skips an extra byte, the next line starts inside
another instruction. The error can spoil an entire screen of code.

Execution remains the authority. The disassembler's tables are a deliberately
separate representation optimized for names, syntax, and byte lengths. Tests
cross-check representative encodings and indexed forms, while [Chapter 6, *Trusting the CPU*](ch06-trusting-the-cpu.md) develops the broader strategy for detecting drift between
the two representations and between CoCoVM and reference emulators.

## Building Your Own Core

The main lesson is not the exact arrangement of Rust modules. It is that the
boundaries follow observable obligations:

- the bus owns all reads and writes, including side effects;
- the top-level dispatch is the opcode authority;
- address helpers return both an address and timing;
- ALU helpers own flag behavior while instruction families own bus traffic;
- stack and interrupt helpers preserve transfer order;
- every program-visible load of S passes through the NMI-arming path; and
- disassembly consumes exactly the bytes execution would, without speculative
  reads.

Each boundary creates a place to test a different kind of fact. A flat bus
tests register results. A recording bus tests transaction order. Indexed tests
pin addresses and extra cycles. Stack tests pin byte layout and cross-width
transfer rules. Interrupt tests pin masks, frames, wake states, and cumulative
costs. Undocumented behavior is isolated and tied to measurements instead of
being generalized from the tidy parts of the opcode map.

Go back to `STA ,X+`. Give the core a recording bus and put a recognizable
byte in A. You can check the address and value of the write, inspect X after
`step`, and compare the cycle count with the six you worked out earlier.
You can run the whole experiment before BASIC draws its first character.

That still leaves the hardest question: how do we know all of those local
answers match a real MC6809? [Chapter 6](ch06-trusting-the-cpu.md) turns from construction to
evidence—family tests, ROM walks, exerciser programs, and first-divergence trace
comparison.
