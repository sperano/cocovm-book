# The MC6809 Programmer's Model

Reset a CoCo 3 and the processor reads two bytes from the top of memory. Those
bytes form `$8C1B`, the address of the first instruction in the system ROM. The
ROM masks interrupts, loads `$0A` into accumulator A, and stores it at `$FF90`.
Three instructions into the boot, the CPU has already used an immediate operand,
changed the condition codes, formed a 16-bit address, and crossed the boundary
from ROM into an I/O register.

To follow that short sequence, you need the MC6809's *programmer's model*: the
registers and rules visible to machine code. It is smaller than the physical
processor. There are no package pins, clock phases, or internal temporary
registers here. There are named registers, addressing modes, instruction
encodings, stacks, vectors, and cycle counts. This is also the contract a CPU
emulator must implement. If one flag, postbyte, or stacked byte is wrong, the
ROM eventually takes a different path.

The MC6809 rewards learning this contract. Its two stack pointers make reentrant
code practical. Its direct-page register moves a frequently used 256-byte page
without rewriting the program. PC-relative indexed addressing supports code
that can be relocated. Its instruction families apply with unusual consistency
across registers and addressing modes. By the end of this chapter, you can read
the cold-start sequence, decode an indexed operand, predict a conditional
branch, and draw the exact frame an interrupt leaves on the stack.

## A Register Set Built for Programs

The processor presents ten named registers. A and B are 8-bit accumulators. They
can be used separately, or together as the 16-bit accumulator D, with A as the
high byte and B as the low byte. D is a view of the pair rather than additional
storage: loading D changes A and B, and changing B changes the low half of D.
That arrangement gives 8-bit code compact arithmetic while allowing operations
such as `LDD`, `STD`, `ADDD`, `SUBD`, and `MUL` to work on a 16-bit value.

X and Y are 16-bit index registers. Indexed addressing can add a constant
or an accumulator to either one. PC-relative forms use PC as the base.
U and S are also 16-bit registers, but convention gives them stack roles. S is the system or hardware
stack used by subroutines and interrupts. U is the user stack and is available
to an operating system, language runtime, or application. The instruction set
treats X, Y, U, and S as the four choices in the indexed-addressing register
field, so a stack pointer can also walk a data structure.

PC is the 16-bit program counter. Most instruction fetches advance it as bytes
are consumed. Relative branches and PC-relative indexed modes add a signed
offset to the PC *after* the operand bytes have been fetched. This rule makes a
displacement describe a target relative to the following instruction.

DP is the 8-bit direct-page register. A direct operand supplies only the low
byte of an address; DP supplies the high byte. If DP is `$04`, `LDA <$20` reads
`$0420`. Changing DP therefore moves the direct page without changing those
one-byte operands. Reset sets DP to zero, so direct accesses initially select
`$0000` through `$00FF`.

CC is the 8-bit condition-code register. It combines arithmetic results,
interrupt masks, and the description of an interrupt frame. Figure 4-1 places
the whole programmer-visible register set in one view.

![The MC6809 programmer-visible register set](images/fig-04-01-register-set.svg)
*Figure 4-1. The MC6809 programmer-visible register set.*

CoCoVM stores A and B separately and reconstructs D when needed. The shape of
the `MC6809` struct follows Figure 4-1 directly: 8-bit fields for A, B, DP, and
CC; 16-bit fields for X, Y, U, S, and PC. Additional fields record total cycles,
the running or waiting state, and whether NMI recognition has been armed. Those
last fields are emulator state rather than registers machine code can name.

### Reading the condition codes

From bit 7 down to bit 0, CC reads E, F, H, I, N, Z, V, C. CoCoVM gives each bit
a named mask:

```rust,ignore
/// Condition Code register bit masks. CC = `E F H I N Z V C`.
pub mod cc {
    pub const CARRY: u8 = 0x01;
    pub const OVERFLOW: u8 = 0x02;
    pub const ZERO: u8 = 0x04;
    pub const NEGATIVE: u8 = 0x08;
    pub const IRQ_MASK: u8 = 0x10;
    pub const HALF_CARRY: u8 = 0x20;
    pub const FIRQ_MASK: u8 = 0x40;
    pub const ENTIRE: u8 = 0x80;
}
```
*Listing 4-1. Named condition-code masks (`crates/mc6809/src/lib.rs`, lines 51–61).*

C is the carry or borrow bit. Unsigned comparisons use it with Z: `BHI` takes a
branch when both C and Z are clear, while `BLS` takes one when either is set. V
records signed overflow, meaning the mathematical signed result did not fit in
the destination width. N copies the result's most significant bit, and Z says
the result is zero. Signed comparisons combine N and V: `BGE` tests N = V,
`BLT` tests N != V, and the greater-than and less-than-or-equal forms add Z.

I masks the regular IRQ input when set. F separately masks FIRQ. Reset sets both
mask bits, giving firmware time to establish a stack and initialize devices.
H is half carry, the carry from bit 3 into bit 4 used by decimal adjustment.
Not every arithmetic instruction changes every flag; preserving an unaffected
flag is part of the instruction's behavior.

E means *entire*. On an interrupt frame, E=1 says all registers were stacked;
E=0 says the short FIRQ frame contains only CC and PC. `RTI` pulls CC first and
uses the restored E bit to decide which remaining registers to pull. E is thus
both processor state and a compact description attached to a saved context.

![The eight bits of the MC6809 condition-code register](images/fig-04-02-condition-code.svg)
*Figure 4-2. The eight bits of the MC6809 condition-code register.*

The branch names encode whether a comparison is signed or unsigned. *Higher*
and *lower* (`BHI`, `BLS`, `BHS`, `BLO`) are unsigned relations and consult C.
*Greater* and *less* (`BGT`, `BLE`, `BGE`, `BLT`) are signed relations and
consult N and V. `BEQ` and `BNE` need only Z, so they work after either kind of
comparison. This vocabulary prevents signedness from being an invisible
property of a generic “greater than” branch.

## Six Basic Ways to Name an Operand

An opcode says what to do; its addressing mode says where the operand comes
from. The MC6809's basic modes are inherent, immediate, direct, extended,
relative, and indexed.

An *inherent* instruction has no explicit operand. `MUL`, `RTS`, and `SYNC`
already imply everything they use. An *immediate* operand is encoded after the
opcode: `LDA #$0A` takes one byte, while `LDX #$1234` takes two in big-endian
order. Immediate values are data, not addresses.

A *direct* operand has an 8-bit address byte joined to DP. It saves one byte and
usually one cycle compared with an *extended* operand, which supplies the full
16-bit address. The reset code's `STA $FF90` is extended because `$FF90` cannot
be reached through the reset value DP=$00. Code that repeatedly uses an OS data
page can load DP once and then use direct instructions throughout.

A *relative* operand is a signed displacement from the PC after the operand.
Short branches use an 8-bit displacement, reaching 128 bytes backward through
127 bytes forward from the following instruction. `LBRA`, `LBSR`, and the
`$10`-prefixed long conditional branches use 16 bits. Relative control flow and
PC-relative data access are the foundation of position-independent code: the
same bytes keep their internal relationships when moved together.

Indexed mode is a small language of its own. The opcode is followed by a
*postbyte*. Its high bit first selects one of two layouts.

When bit 7 is zero, the postbyte is `0 rr nnnnn`. The two-bit `rr` field selects
X, Y, U, or S. The five-bit value is a signed displacement from -16 through
+15. `LDA 5,X` and `LDB -1,U` fit in an opcode and one postbyte. This compact
form cannot be indirect.

When bit 7 is one, the layout is `1 rr i mmmm`. The register field normally has
the same four choices. The `i` bit asks for indirection: the first calculation
finds a 16-bit pointer, and that pointer becomes the effective address. The low
nibble selects the calculation:

- `,R`, `,R+`, `,R++`, `,-R`, and `,--R` use the register directly and may
  update it after or before the access.
- `A,R`, `B,R`, and `D,R` add a signed accumulator value to the register.
- An extra 8-bit or 16-bit signed constant can follow the postbyte.
- An 8-bit or 16-bit displacement from PCR targets data relative to the next
  instruction.
- Extended indirect reads a 16-bit pointer from the absolute address that
  follows the postbyte; its syntax is `[$1234]`.

![The indexed postbyte and its submodes.](images/fig-04-03-indexed-postbyte.svg)
*Figure 4-3. The indexed postbyte and its submodes.*

The timing cost depends on the form. `,R` adds no indexed cycles to an
instruction's base. A 5-bit offset adds one; auto-update and longer offsets add
more; indirection adds the pointer read. CoCoVM's effective-address decoder
returns both the address and this extra cycle count:

```rust,ignore
pub(crate) fn ea_indexed(&mut self, bus: &mut impl Bus) -> (u16, u32) {
    let pb = self.fetch_u8(bus);

    // 5-bit signed constant offset — the only non-indirect-capable form.
    if pb & 0x80 == 0 {
        return self.ea_indexed_offset5(pb);
    }

    self.ea_indexed_full(bus, pb)
}

// ...

/// The `1 rr i mmmm` postbyte form: dispatch by sub-mode, then apply the
/// indirect fetch (`[...]`) if the indirect bit is set.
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
*Listing 4-2. Selecting an indexed-postbyte layout and applying indirection (`crates/mc6809/src/addressing.rs`, lines 50–90).*

The submode function handles pre- and post-update carefully. `,X+` uses the old
X as the address and then increments it; `,-X` decrements first. PC-relative
forms fetch their displacement before adding it, so `self.pc` already points at
the next instruction. These ordering details are observable when the source or
destination overlaps a register being updated.

Reserved postbytes need restraint. CoCoVM falls back to a plain register address
for undefined submodes, and its common full-form path can apply indirection to
encodings whose one-byte auto-update forms are not indirectable on documented
silicon. This is defensive emulator behavior, not a claim about real hardware.
Documented modes and their cycle costs have dedicated tests; programs should not
depend on the reserved cases.

## The Instruction Set as Families

An opcode map looks like 256 unrelated boxes until you group it by operation
and addressing mode. The MC6809 becomes easier to read when treated as a set of
families.

Loads and stores move 8-bit or 16-bit values. Loads set N and Z from the value
and clear V; stores set those flags from the stored value as well. Arithmetic
includes 8-bit add, add-with-carry, subtract, subtract-with-borrow, and compare,
plus 16-bit operations on D and comparisons of the index and stack registers.
`MUL` multiplies unsigned A by unsigned B and places the 16-bit result in D.
`SEX` sign-extends B into D. `DAA` adjusts A after binary-coded-decimal addition.

Logic includes AND, OR, exclusive OR, and `BIT`, which updates flags without
storing the result. Read-modify-write operations negate, complement, shift,
rotate, increment, decrement, test, or clear an accumulator or memory byte.
`TST` changes flags without writing memory. This distinction matters on an I/O
address, where a write can trigger a device even when it repeats the old value.

Branches share the low nibble of their opcodes between short and long forms.
Control transfer includes `JMP`, `JSR`, `BSR`, `LBSR`, `RTS`, and `RTI`.
`LEAX`, `LEAY`, `LEAU`, and `LEAS` expose the indexed effective-address
calculation without reading the resulting address. This makes stack-frame
allocation and pointer arithmetic use the same addressing language as loads.

The base opcode page cannot hold every combination. Opcode `$10` introduces a
second page containing long conditional branches, operations on Y and S, D/Y
comparisons, and `SWI2`. Opcode `$11` introduces a smaller page with U/S
comparisons and `SWI3`. The prefix is part of the instruction, not a mode that
persists. The next instruction returns to the base page.

CoCoVM's top-level dispatcher mirrors this organization. It fetches one opcode,
sends `$10` and `$11` to their page dispatchers, and groups the base page into
branches, control transfers, interrupt operations, loads and stores, ALU
operations, logic, and read-modify-write ranges. Each `step` returns the cycles
for the completed instruction. Undecoded illegal opcodes act as two-cycle NOPs;
the disassembler displays them as `???` while consuming the same number of
bytes as execution.

Orthogonality here does not mean every operation accepts every register and
mode. It means recurring patterns reduce exceptions. Once you understand how
direct, indexed, and extended forms obtain an operand, the same machinery
serves many instruction families. The remaining exceptions—the prefix pages,
register-pair postbytes, stack masks, and interrupt frames—are explicit.

## Two Stacks and Register Transfers

Both stacks grow downward. A push decrements the selected stack pointer before
storing; a pull reads before incrementing. Sixteen-bit values remain big-endian,
with the high byte at the lower address. `JSR`, `BSR`, and `LBSR` push their
return address on S, and `RTS` pulls it.

`PSHS` and `PULS` operate on S. `PSHU` and `PULU` operate on U. Their operand is
an 8-bit register mask: bit 0 selects CC, then A, B, DP, X, Y, the *other* stack
pointer, and PC through bit 7. For an S instruction bit 6 means U; for a U
instruction it means S.

The mask does not define an arbitrary transfer order. Push order is PC, other
stack pointer, Y, X, DP, B, A, CC. Because the stack descends, CC ends at the
lowest address and is the first value pulled. Pull order is the exact inverse:
CC, A, B, DP, X, Y, other stack pointer, PC. A push or pull costs a five-cycle
base plus one cycle per transferred byte. The mask therefore describes both
the layout and a variable timing cost.

`TFR` and `EXG` use a different postbyte. Its high nibble names the source or
first register; its low nibble names the destination or second. Codes `$0` through
`$5` select the 16-bit D, X, Y, U, S, and PC registers. Codes `$8` through `$B` select
the 8-bit A, B, CC, and DP registers.

Same-width transfers are unsurprising. Mixed widths expose actual MC6809 rules
that an emulator cannot replace with a generic cast. A 16-to-8 `TFR` keeps the
low byte. A or B transferred to 16 bits receives `$FF` as its high byte, while
CC or DP transferred to 16 bits duplicates the byte. Mixed-width `EXG` has
order-dependent details, especially for CC and DP, and overlapping D with A or
B also makes write order visible. CoCoVM isolates those rules in `regs.rs` and
tests the odd combinations rather than assuming assemblers will reject them.

## Interrupts: Saving Enough State

The MC6809 has three external interrupt inputs and three software interrupt
instructions. NMI is non-maskable once armed. IRQ obeys I, and FIRQ obeys F.
`SWI`, `SWI2`, and `SWI3` always enter through their respective vectors. Reset
has its own vector but does not stack an interrupted context.

IRQ, NMI, and SWI save a *full frame* on S. The processor sets E and pushes PC,
U, Y, X, DP, B, A, and CC, twelve bytes total. FIRQ is fast because it clears E
and saves only PC and CC, three bytes total. Its handler must preserve any other
registers it changes. Figure 4-4 shows the memory layout after the pushes have
finished; S points at CC in either frame.

![Full and FIRQ interrupt stack frames on S.](images/fig-04-04-interrupt-stack-frames.svg)
*Figure 4-4. Full and FIRQ interrupt stack frames on S.*

The vectors occupy the final fourteen bytes of the 16-bit address space. Each
is a big-endian address read from a fixed pair:

![The vector table at the top of memory.](images/fig-04-05-vector-table.svg)
*Figure 4-5. The vector table at the top of memory.*

`RTI` first pulls CC. If the restored E bit is set, it pulls the rest of the full
frame; otherwise it pulls only PC. This lets the same return instruction handle
both frame shapes. It also means software that edits a stacked CC byte can
change how much state `RTI` expects, usually with unpleasant results.

NMI has an extra power-on rule. CoCoVM ignores it until a program action loads
S. Before then there is no valid destination for a frame. `LDS`, `LEAS`, a
transfer or exchange into S, `PULU` selecting S, and indexed writeback through S
all arm NMI recognition. Ordinary stack arithmetic during a push, pull,
subroutine, or interrupt does not. The code records this with `nmi_armed`, which
reset clears.

`SYNC` and `CWAI` both stop instruction execution while waiting, but they make
different promises. `SYNC` stacks nothing. Any asserted interrupt line ends the
wait; if that interrupt is masked, execution resumes at the next instruction
without entering a handler. An unmasked interrupt then stacks its normal frame.

`CWAI` first ANDs CC with its immediate mask, sets E, pushes a full frame once,
and waits for an unmasked interrupt. On acceptance, the CPU reads the vector
without stacking the frame again. This is useful when a program wants to enable
selected interrupts and sleep with a complete context already saved. CoCoVM's
state distinguishes running, syncing, and waiting so an idle `step` consumes a
cycle without fetching an opcode.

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
*Listing 4-3. Full versus fast interrupt entry, with CWAI's already-stacked frame (`crates/mc6809/src/lib.rs`, lines 288–313).*

The check for `State::Waiting` is the CWAI rule in code: skip the second push.
The `entire` argument chooses both E and the mask passed to the shared stack
operation. Only after the frame is settled does the routine update interrupt
masks, read the vector, and resume execution.

## Cycles Are Part of the Result

An instruction does not return only new registers and memory. It consumes a
documented number of processor cycles. `NOP` takes two. A short conditional
branch takes three whether or not it branches in CoCoVM's model. A long
conditional branch takes five when not taken and six when taken. Indexed
instructions add the cost returned by the postbyte decoder. Push and pull costs
grow with the number of selected bytes.

Interrupt entry has timing too. CoCoVM charges 19 cycles for a running full
external interrupt and 10 for FIRQ. Waking from `SYNC` adds an escape cycle.
`CWAI` accounts for 16 cycles through the completed stack and four more when an
interrupt wakes it, for 20 in all. The reset sequence itself is not added to the
core's cumulative cycle counter.

Why preserve these numbers in an instruction-level interpreter? The rest of the
machine advances from them. Video crosses scanline boundaries, cassette input
changes with time, audio transitions receive cycle positions, and interrupt
sources become visible between instructions. A CPU that computes the right A
but returns the wrong cycle count eventually presents the wrong machine to the
ROM.

Open [Appendix B, *MC6809 Opcode Map and Cycle Table*](appendix-b-mc6809-opcodes.md). Select the opcode and
addressing mode, then add indexed-postbyte cost or the number of stack bytes as
specified. Also note conditional timing such as a taken long branch. CoCoVM
keeps these decisions beside execution instead of deriving them afterward,
because the executed path already knows which form was used.

## Forty Instructions from Reset

The reset vector in the CoCo 3 ROM used by the tests contains `$8C1B`. CoCoVM's disassembler
test checks that vector, decodes the opening sequence, and advances by each
decoded instruction length so a bad length cannot silently move the next decode
into an operand.

```rust,ignore
let expected: &[(u16, &str, &str, u8)] = &[
    (0x8C1B, "ORCC", "#$50", 2),
    (0x8C1D, "LDA", "#$0A", 2),
    (0x8C1F, "STA", "$FF90", 3),
    (0x8C22, "CLR", "$FFDE", 3),
    (0x8C25, "JMP", "$C000", 3),
    // ...
```
*Listing 4-4. The first five instructions at the CoCo 3 reset entry (`crates/mc6809/tests/disasm/rom_and_scan.rs`, lines 50–55).*

Reset has already set I and F. `ORCC #$50` sets those same two mask bits
explicitly, documenting the firmware's intent. `LDA #$0A` demonstrates an
8-bit immediate load. `STA $FF90` is the first I/O write: it writes GIME INIT0,
the configuration register that selects the ROM map. The
store uses an extended address and updates N, Z, and V as a store instruction
requires. `CLR $FFDE` touches a SAM/GIME control address and leaves Z set. The
jump then continues at `$C000`.

The first forty retired instructions are more repetitive than forty lines of a
manual. A local trace of the pinned ROM—not a sequence pinned by a committed
test—shows the ROM at `$C000` masking interrupts again, loading S with `$5EFF`,
loading A with `$12` and B with `$10`, and loading X with `$FFB0`. Loading S
arms NMI recognition. The trace shows the loop at `$C00D` storing A through
`,X+`, decrementing B, and branching back while B is nonzero. Most of the
forty-instruction trace is this three-instruction loop walking X upward from
`$FFB0`. It demonstrates why the indexed postbyte earns its complexity: one
instruction performs the store and pointer advance, while a condition-code
result from `DECB` drives `BNE`.

The trace records registers immediately before each instruction. At `$C00D`, X
starts at `$FFB0`; after `STA ,X+`, the next trace line shows `$FFB1`. `DECB`
changes B from `$10` to `$0F` and clears Z, so `BNE` returns to `$C00D`. The same
pattern repeats. This is a compact initialization loop expressed through four
parts of the programmer's model: an index register, an auto-increment postbyte,
an arithmetic flag, and a relative branch.

The emulator verifies this level in layers. The boot test pins the jump to
`$C000` and the resulting palette writes, but not the intervening instruction
sequence. Unit tests drive every documented
indexed form through real load, store, or LEA instructions and assert the
effective address, register side effects, and exact cycle count. Stack tests
assert byte order, fixed register order, mixed-width transfers, and variable
cycles. Interrupt tests check mask behavior, full and fast frames, `RTI`, NMI
arming, masked `SYNC` wakeups, and CWAI's single saved frame. The ROM disassembly
test anchors those isolated rules to code the CoCo 3 actually boots.

There is no per-instruction JSON conformance suite for the MC6809 comparable to
ones available for some other processors. CoCoVM's design therefore calls for
the self-checking `cputest` program and trace comparison against XRoar or MAME,
as revisited in [Chapter 6, *Trusting the CPU*](ch06-trusting-the-cpu.md). The
documented user-mode instruction set is implemented; reserved indexed encodings
and illegal opcodes remain places where emulator policy must not be mistaken for
a verified statement about silicon.

The programmer's model now turns the reset trace from a stream of bytes into a
sequence of state changes. Registers hold the working state, CC tells you whether
to take a conditional branch, and addressing modes turn operands into locations.
Stacks preserve context, vectors redirect execution, and cycles keep the CPU synchronized with the
machine. [Chapter 5, *Building the CPU Core*](ch05-building-the-cpu-core.md) uses this contract from the other side: it builds the
fetch, decode, effective-address, ALU, and dispatch machinery that makes each of
those promises true.
