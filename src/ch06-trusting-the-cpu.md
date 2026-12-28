# Trusting the CPU

An emulator can reach the BASIC prompt with a broken CPU. The cold-start path
uses only a fraction of the MC6809's instruction set, and much of it uses
ordinary operands. A wrong overflow flag may wait for a signed comparison. A
bad indexed postbyte may wait for a game. An interrupt can push the right bytes
in the wrong order and fail only when `RTI` tries to restore them. Booting is
evidence, but it is not a verdict.

Other processor projects can test each instruction against a large corpus of
input and output states. The 6809 has no equivalent corpus in the source tree,
so CoCoVM builds confidence from evidence that fails in different ways. Small
tests pin down instruction families and cycle counts. The disassembler checks
the core's idea of instruction boundaries against independently decoded ROM
bytes. Whole-machine traces compare the state before every instruction with a
reference emulator. A self-checking exerciser can add broad coverage without
depending on a particular boot path.

No one layer proves the core correct. Together they make an error local and
explainable. This chapter shows how those layers fit, where the current evidence
is strong, and where it remains a plan rather than a result. We end with the
most useful CPU-debugging question: where is the first state that differs?

## Three Kinds of Evidence

The missing artifact is a *per-instruction conformance suite*: a collection of
machine-readable cases that supplies an initial processor state and memory,
executes one instruction, and specifies the final registers, flags, memory
accesses, and timing. The TomHarte SingleStepTests project supplies that style
of evidence for several processor families, but CoCoVM's design notes record no
such suite for the 6800-family 8-bit processors. The `mc6809` crate therefore
does not import a neutral set of cases for every opcode and operand.

That absence changes the verification strategy. Hand-written unit tests are
precise but share the implementer's interpretation of the specification. A ROM
boot exercises real software but visits only the path that configuration takes.
A reference emulator has much broader history behind it, but it can share the
same misunderstanding or differ deliberately at an undefined encoding. An
exerciser covers many combinations, but its expected answers are another
implementation of the specification.

![The three legs of CPU verification](images/fig-06-01-three-legs.svg)
*Figure 6-1. The three legs of CPU verification: focused tests, reference traces, and self-checking exercisers.*

Figure 6-1 is a stool rather than a ladder. The legs are valuable because their
failure modes differ. Focused tests tell you exactly which contract broke.
Trace comparison tells you whether a long, real execution agrees with another
implementation. An exerciser reaches instruction and addressing-mode
combinations the system ROM may never use. The disassembler cuts across the
first two: if it consumes a different number of bytes from the execution core,
even two correct-looking state streams cannot stay aligned.

CoCoVM's crate header states the intended scope clearly. It implements the
documented user-mode instruction set, both prefix pages, all addressing modes,
and the interrupt set, with per-instruction cycle counts. It also gives illegal
opcodes an explicit policy. That is the claim the evidence must support; it is
not evidence by itself.

## Family Tests as Executable Specifications

The hand-written tests are organized around mechanisms rather than a flat
opcode table. That follows the core's implementation. One arithmetic helper
serves many addressing modes; one indexed decoder serves many instruction
families; one stack engine serves subroutines, software interrupts, hardware
interrupts, and explicit push and pull instructions. A test at each seam can
cover more than one opcode while still naming an exact behavior.

The main files divide the work this way:

| Test file | Contract it pins down |
| --- | --- |
| `tests/alu.rs` | 8-bit addition, subtraction, compare, carry, half carry, overflow, and addressing-mode costs |
| `tests/branches.rs` | every condition-code predicate, signed offsets, taken and untaken long-branch timing |
| `tests/indexed.rs` | postbyte forms, signed offsets, auto-update order, indirection, PCR bases, and extra cycles |
| `tests/interrupts.rs` | software and external interrupts, full and partial frames, NMI arming, `SYNC`, and `CWAI` |
| `tests/stack.rs` | jumps, calls, transfers, exchanges, register masks, byte order, and byte-dependent costs |
| `tests/wide.rs` | 16-bit arithmetic, compares, loads and stores, including prefix-page timing |

An assertion about the value alone is incomplete when software observes flags
or elapsed cycles. The indexed tests make this especially visible. `LDA 5,X`
must read the right byte *and* cost the four-cycle indexed load plus the
one-cycle five-bit displacement. Auto-increment must use the old address,
advance the chosen register by the right amount, and add the right surcharge.
The test names separate those obligations so a failure points back to one rule.

```rust,ignore
#[test]
fn offset5_positive() {
    // LDA 5,X   postbyte 0RRnnnnn = 000_00101 = 0x05
    let mut s = prog(&[LDA_INDEXED, 0x05]);
    s.cpu.x = 0x2000;
    s.set_mem(0x2005, 0x42);
    let cycles = s.step();
    assert_eq!(s.cpu.a, 0x42);
    assert_eq!(s.cpu.x, 0x2000); // unchanged
    assert_eq!(cycles, 5); // 4 + 1
}
```
*Listing 6-1. One indexed test checks the result, writeback, and timing (crates/mc6809/tests/indexed.rs, lines 31–41).*

Cycle assertions are not performance tests. They are functional tests for a
clocked machine. A short branch costs three cycles whether it is taken or not.
A prefixed long conditional branch costs five when not taken and six when
taken. `MUL` costs eleven. A push or pull adds one cycle per transferred byte,
so a mask containing a 16-bit register adds two. The tests write these numbers
next to the state assertions instead of leaving timing to a later integration
test.

Interrupts show why this matters. A regular IRQ entering a running processor
costs 19 cycles and stacks the entire frame. FIRQ costs 10 and stacks only CC
and PC. `CWAI` spends 16 cycles masking CC and stacking its frame, then the
accepted interrupt spends the remaining four-cycle vector sequence. Leaving
`SYNC` costs one cycle before any interrupt entry cost. A model can produce the
right handler PC and still advance the rest of the machine at the wrong time;
the cycle assertions catch that second failure.

The suite also records boundaries where references disagree. NMI recognition
is inhibited after reset until software loads S. CoCoVM treats `LDS`, `LEAS`,
transfer or exchange into S, `PULU S`, and indexed writeback through S as loads,
but ordinary stack-pointer movement does not arm NMI. The source comment says
XRoar and MAME do not choose exactly the same boundary. Tests establish
CoCoVM's policy; they do not turn that disputed behavior into a claim about
every physical MC6809.

This is the first limit of family tests: they prove what was written down. A
missing case is invisible. Code coverage can show that an opcode arm ran, but
it cannot show that the expected flags came from an independent authority. The
other legs exist to challenge the same implementation from outside its local
structure.

## The Disassembler Checks the Boundaries

Execution and disassembly answer different questions. `step` fetches bytes,
changes registers and memory, and returns a cycle count. `disassemble` reads
bytes through a callback and returns a mnemonic, operand text, and length
without changing CPU state. If an indexed postbyte or prefix page has the wrong
length in either path, the two views stop agreeing about where the next opcode
begins.

The ROM test starts with a fact that does not come from either decoder: the
CoCo 3 reset vector contains `$8C1B`. It then checks a hand-decoded sequence at
that address. The sequence includes immediate, extended, stack, direct,
indexed, and page-10 instructions, so the accumulated length crosses several
decoder paths.

```rust,ignore
let expected: &[(u16, &str, &str, u8)] = &[
    (0x8C1B, "ORCC", "#$50", 2),
    (0x8C1D, "LDA", "#$0A", 2),
    (0x8C1F, "STA", "$FF90", 3),
    (0x8C22, "CLR", "$FFDE", 3),
    (0x8C25, "JMP", "$C000", 3),
    // ...
    (0x8C37, "PSHS", "A,B,X", 2),
    (0x8C39, "LDX", "$88", 2),
    (0x8C3B, "LDB", "$E7", 2),
    (0x8C3D, "LBNE", "$F7AE", 4),
    (0x8C41, "LDB", "1,S", 2),
];

let mut pc = 0x8C1Bu16;
let mut read_fn = read;
for &(addr, mnemonic, operand, len) in expected {
    assert_eq!(pc, addr, "pc drifted before decoding {mnemonic}");
    let insn = disassemble(&mut read_fn, pc);
    assert_eq!(insn.mnemonic, mnemonic, "at ${pc:04X}");
    assert_eq!(insn.operand, operand, "at ${pc:04X}");
    assert_eq!(insn.len, len, "at ${pc:04X}");
    pc = pc.wrapping_add(insn.len as u16);
}
```
*Listing 6-2. Hand-decoded ROM addresses turn instruction length into an accumulated check (crates/mc6809/tests/disasm/rom_and_scan.rs, lines 50–78).*

The accumulating `pc` is the important part. If the decoder reports three
bytes for the two-byte `PSHS`, the next iteration fails at `$8C39`, even if the
mnemonic and operand looked plausible at `$8C37`. A second test performs the
same walk over a short hand-assembled buffer whose instructions range from one
to three bytes.

The name “ROM walk” deserves a precise reading. At the pinned commit, this is
not a sweep over every byte or every reachable instruction in `coco3.rom`. It
checks the 16 hand-decoded instructions shown in Listing 6-2, plus the separate
synthetic sequence. That is a useful cross-check for prefix and operand lengths,
not exhaustive proof that execution and disassembly agree for every encoding.

Nor is the disassembler fully independent of the project: it was written from
the same instruction set knowledge as the executor. Its strength is structural
independence. It has a different API, does not call `step`, and must account for
every consumed byte explicitly. A shared mistaken interpretation can survive;
an accidental length mismatch is much less likely to do so.

## One Trace Language for Three Producers

A trace makes the whole machine repeat its reasoning one instruction at a
time. CoCoVM captures the CPU state immediately before an instruction:
PC, A, B, X, Y, U, S, DP, and CC. The standalone `trace` example, the debugger
ring buffer, and debugger export all use the same `TraceEntry::format` method.
That shared format removes a class of comparison bugs in which two CoCoVM tools
print different subsets or capture on opposite sides of the instruction.
The line contains no opcode, mnemonic, or cycle counter. Instruction text can
come from the reference tracelog or a disassembly at PC, while cycle
verification remains the job of focused tests.

```rust,ignore
/// One entry in the instruction trace ring: the CPU register file captured
/// immediately BEFORE an instruction retired. Formatted identically to
/// `examples/trace.rs`'s `log_state` for MAME trace-diffing.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct TraceEntry {
    pub pc: u16,
    pub a: u8,
    pub b: u8,
    pub x: u16,
    pub y: u16,
    pub u: u16,
    pub s: u16,
    pub dp: u8,
    pub cc: u8,
}

// ...

pub fn format(&self) -> String {
    format!(
        "{:04X}:  A={:02X} B={:02X} X={:04X} Y={:04X} U={:04X} S={:04X} DP={:02X} CC={:02X}",
        self.pc, self.a, self.b, self.x, self.y, self.u, self.s, self.dp, self.cc
    )
}
```
*Listing 6-3. Every CoCoVM trace producer emits the same pre-instruction state (crates/coco-core/src/debug.rs, lines 136–150 and 168–175).*

Pre-instruction state makes causality one line indirect. If line *n* agrees and
line *n + 1* differs in A, the instruction at line *n* produced the difference.
This convention is more useful than printing after execution because PC on the
agreeing line identifies the responsible instruction. It also means an
interrupt delivered between instructions may appear first as a PC jump rather
than as an opcode's changed register.

The standalone example has two modes. Without a cartridge it repeatedly
captures state and calls `step_cpu_raw`, deliberately omitting peripheral
timing and interrupts. This produces a deterministic cold-start stream that
can be compared until BASIC first enables interrupts. With a cartridge it uses
`Machine::step_instruction`, which includes interrupt servicing, scanline and
field transitions, and GIME timer ticks. The first mode isolates CPU execution;
the second admits the machine timing that can expose integration errors.

The debugger records the same snapshot only when tracing is enabled. Its ring
has a bounded capacity and discards the oldest entry when full. Export walks
the ring oldest first and adds one newline per formatted entry. That makes an
interactive failure reproducible with the same comparison tool used for a
headless boot, without inventing a debugger-only file format.

## Aligning CoCoVM with MAME

MAME's debugger can put the same registers in front of each disassembled
instruction. The debug script preserved in `tools/tracediff.py` starts a
register-augmented trace, sets a breakpoint at the first ROM IRQ vector, runs,
then stops tracing and quits. The corresponding MAME command disables video,
sound, and throttling. Stopping before the first IRQ keeps the comparison in the
deterministic window where peripheral scheduling cannot shift one stream.

MAME and CoCoVM do not necessarily print the same first row. MAME commonly
omits the reset entry that CoCoVM includes. Comparing line 1 with line 1 would
therefore report a cascade that is only a leading offset. `find_offset` tries
the first four positions on each side and requires 200 consecutive matching
PCs before accepting an alignment.

```rust,ignore
def find_offset(a, b, run=200, window=4):
    """Return (ai, bi) start indices giving a stable >=run PC match, or None."""
    for ai in range(window):
        for bi in range(window):
            ok = True
            for k in range(run):
                if ai + k >= len(a) or bi + k >= len(b):
                    ok = False
                    break
                if a[ai + k]["PC"] != b[bi + k]["PC"]:
                    ok = False
                    break
            if ok:
                return ai, bi
    return None
```
*Listing 6-4. Stable PC runs align streams with different leading entries (tools/tracediff.py, lines 85–99).*

This alignment assumes both streams agree early and differ by at most three
leading rows. If the reset vectors differ, the ROM images differ, or the first
CPU error appears inside the 200-row proving run, the tool exits instead of
guessing. That refusal is useful. Before debugging an instruction, verify both
emulators use the same ROM, reset vector, machine configuration, and interrupt
window.

After alignment, the tool compares full state while PC agrees. It records the
first register mismatch, then continues collecting mismatches until a PC
desynchronization or the end of either stream. Every mismatch is attributed to
the previous row's PC—the instruction that produced the new state—and grouped
under that address.

![An annotated trace diff from agreement to grouped divergence](images/fig-06-02-trace-diff.svg)
*Figure 6-2. A trace diff attributes the first bad state to the preceding PC and groups later mismatches by that producing instruction.*

Grouping is more than presentation. A wrong flag can survive for thousands of
instructions, perturb many later comparisons, and finally change a branch.
Interrupt delivery can add repeated PC discontinuities that obscure the
original error. Grouping by producing PC collapses those symptoms into a small
set of sites. The first site is normally the one to investigate; later sites
may be consequences.

The `--pc-only` option answers a narrower question: do both implementations
follow the same instruction stream? It ignores register differences until one
changes control flow. That is useful for quickly locating a branch consequence,
but it throws away the earlier state mismatch that may explain the branch.
Full-state comparison should be the default.

The repository names XRoar as a second reference, but it does not preserve an
XRoar command or parser at the pinned commit. `tracediff.py` parses CoCoVM's
format and the MAME tracelog format. An XRoar comparison therefore requires an
external trace configuration or a conversion into one of those formats. MAME
is the reproducible reference path documented in the tree; XRoar remains a
named reference rather than an automated check here.

## A First Divergence, Start to Finish

Consider an `EXG A,X` at `$4000`. Immediately before it, both streams say
A=`$12`, X=`$3456`, and PC=`$4000`. The next instruction begins at `$4002`.
The reference state has A=`$56` and X=`$FF12`; a defective implementation
that zero-extends the 8-bit source has A=`$56` and X=`$0012`.

The line at `$4002` is the first mismatch, but `$4002` did not cause it. The
previous matching line, `$4000`, did. `tracediff.py` reports X as the differing
field and identifies `$4000` as the producing PC. At that point the search is
small: disassemble the two bytes at `$4000`, inspect the exchange rules, and
write the smallest test that reproduces the initial registers and exact final
state.

```rust,ignore
#[test]
fn exg_a_x_sets_ff_high() {
    // EXG A,X: A is first-named (8-bit) -> both operands read/write as
    // 16-bit with A/X's widening rules; A ends up as X's low byte.
    let mut s = Sys::code(0x0000, &[0x1E, 0x81]); // EXG A,X
    s.cpu.a = 0x12;
    s.cpu.x = 0x3456;
    let cycles = s.step();
    assert_eq!(s.cpu.x, 0xFF12);
    assert_eq!(s.cpu.a, 0x56);
    assert_eq!(cycles, 8);
}
```
*Listing 6-5. The minimized exchange case pins the state and timing a trace must produce (crates/mc6809/tests/stack.rs, lines 172–181).*

The current regression test in Listing 6-5 supplies the end of that workflow.
It does not claim that this particular bug was discovered by the trace tool;
it demonstrates how a full-state divergence becomes a permanent, focused
test. The distinction matters. A debugging method is credible when its causal
steps are reproducible, not when its origin story is made tidier than the
evidence permits.

Suppose the two streams instead agree on every register at `$4002` but report
different PCs. First inspect the instruction at `$4000` for a branch, jump,
return, or interrupt boundary. If neither executed control flow, the streams
may no longer describe the same external event. Disable interrupts and repeat.
If raw CPU stepping agrees, the core instruction is probably sound and the
next experiment belongs in interrupt scheduling, vectoring, or device timing.
This “CPU without IRQs” split is one of the project's recorded debugging
techniques.

## Exercisers: Broad, but Not Omniscient

A self-checking 6809 program is the third leg. It runs on the emulated CPU,
performs chosen operations, captures condition codes and results, compares
them with embedded expected values, and reports a failure through a small,
known interface. The same binary can run on physical hardware or another
emulator, which reduces dependence on the host language and the core's test
harness.

CoCoVM's design names Flexemu's `cputest.txt` as a concrete candidate. The
design notes say it was verified on an SGS-Thomson EF6809P and covers
arithmetic and logic, `TFR` and `EXG`, and a broad range of addressing modes,
including indexed pre/post update, indirect, PC-relative, and extended forms.
That provenance is promising, but at the pinned commit the program is not in
the repository and is not run by the test suite. It is planned evidence, not a
green check CoCoVM can currently claim.

Even an integrated exerciser would have limits. It observes only what its
reporting mechanism preserves. It may check final flags without checking bus
access order. It may measure results but not exact cycles. Interrupts and halt
states need an external event source, and undocumented encodings need expected
behavior tied to a particular silicon revision. A program that says “pass” is
strong evidence for its cases, not a certificate for the processor.

The best integration would keep the program fixed, record its provenance, run
it headlessly, and translate each failure into a focused Rust regression test.
That preserves both kinds of value: broad independent coverage and a small
case that tells the next maintainer exactly what changed.

## What We Can Trust

Trust in a CPU core is accumulated, not declared. CoCoVM has detailed family
tests that check results, flags, writeback, stack layout, and cycle counts. It
cross-checks a hand-decoded stretch of the real ROM through an independent
disassembler path. It can emit one pre-instruction state format from headless
execution or the debugger, align that stream with MAME, find the first complete
state difference, and group the fallout by the instruction that produced it.

The remaining gaps are equally concrete. There is no imported case for every
instruction state. The ROM length check is a short known sequence rather than
a complete walk. The XRoar path is not scripted. The named self-checking
exerciser is not integrated. Those are reasons to qualify the evidence, not to
discard it.

When a screen eventually goes wrong, begin before the screen. Reproduce it
headlessly, remove interrupts to separate the CPU from scheduling, and compare
pre-instruction traces. The first different state usually turns a mysterious
boot failure into one opcode, one flag, or one event boundary. Once that case
is a focused test, the core becomes a little less dependent on trust and a
little more dependent on evidence.
