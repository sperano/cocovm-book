# Appendix B. MC6809 Opcode Map and Cycle Table

The debugger shows `$A6 $84` at PC. One step loads A from the address in X
and charges four cycles. Change the second byte to `$00` and you still
read from X. Where does the fifth cycle come from?

The *postbyte* selects the indexed form. `$84` means `,X`. The five-bit
offset in `$00` happens to be zero, and the core charges one cycle to
add it. When a trace differs by a cycle, keep the operand bytes handy.

For the registers and flags an instruction can change, see
[Chapter 4, *The MC6809 Programmer's Model*](ch04-the-mc6809-programmers-model.md). To check a result against a trace,
see [Chapter 6, *Trusting the CPU*](ch06-trusting-the-cpu.md).

## Reading the map

Use the first byte to find the base opcode. If it is `$10` or `$11`,
look up the second byte on that page. Each compact entry gives the
opcode in hexadecimal followed by decimal *bytes/cycles*. For example,
`$86` 2/2 means two bytes and two cycles. A dash marks a missing form.
Both totals include any prefix. Indexed entries include the postbyte.
Add the adjustments below for the form you see.

The counts come from one call to `MC6809::step` in the running state.
The paths here are relative to `crates/mc6809/src/` at the book's pinned
revision. `disasm/tables.rs` supplies the names and modes, and `exec.rs`
and `exec/exec_data.rs` supply the dispatch and timing. For a walk through
the dispatcher, see [Chapter 5, *Building the CPU Core*](ch05-building-the-cpu-core.md).

### Indexed operands

Check bit 7 of the postbyte. When it is clear, bits 6–5 select
X, Y, U, or S in that order, and bits 4–0 hold a signed offset from
−16 through 15. Add **one cycle** and no bytes.

With bit 7 set, use the low hexadecimal digit below. R stands for the
selected register. If bit 4 is set, the core reads a pointer at the
computed address. Add **three more cycles** for that read. The byte
column counts only the displacement or address after the postbyte.

| Low digit | Form | Extra bytes | Extra cycles |
| --- | --- | --- | --- |
| `$0`, `$2` | `,R+`, `,-R` | 0 | 2 |
| `$1`, `$3` | `,R++`, `,--R` | 0 | 3 |
| `$4` | `,R` | 0 | 0 |
| `$5`, `$6` | `B,R`, `A,R` | 0 | 1 |
| `$7`, `$A`, `$E` | Reserved, uses R | 0 | 0 |
| `$8` | 8-bit offset from R | 1 | 1 |
| `$9` | 16-bit offset from R | 2 | 4 |
| `$B` | `D,R` | 0 | 4 |
| `$C` | 8-bit offset from next PC | 1 | 1 |
| `$D` | 16-bit offset from next PC | 2 | 5 |
| `$F` | Absolute address | 2 | 2 |

For example, `$A6 $9F $20 $00` loads A through the pointer at `$2000`.
Start with 2/4 for indexed `LDA`, add 2/2 for the address and 0/3 for
indirection. The instruction occupies four bytes and takes nine cycles.
`addressing.rs` applies the same indirect bit even to reserved forms and
single-byte auto-increment and auto-decrement. Use these timings when
tracing the emulator. The source flags reserved postbytes as undefined
on hardware.

### Stack and interrupt timing

For a push or pull, *n* counts bytes transferred. Each set bit in the
low half of the mask selects one byte (CC, A, B, DP from bit 0 up).
Each set bit in the high half selects two (X, Y, the other stack
pointer, PC). Thus `$34 $12` pushes X and A onto S in 5 + 3 = 8 cycles.
The mask itself occupies one instruction byte (`stack.rs`).

`RTI` pulls CC first. A clear E bit in that saved byte selects the
six-cycle return, and a set E selects the full 15-cycle return.
`SYNC` and `CWAI` show the cost to enter the halt. Each idle step
adds one cycle. Leaving `SYNC` adds one cycle before interrupt handling.
`CWAI` has already stacked the frame, so waking it costs four cycles
(`lib.rs`).

## Base page

For opcodes `$10` and `$11`, continue to [page `$10`](#page-10) or
[page `$11`](#page-11). The [undecoded entries](#undecoded-opcodes)
cover gaps on all three pages.

### Memory and accumulator operations

Look up the high digit by column and the low digit by row. A dagger
(†) marks undocumented forms, including the duplicate encodings of
`NEG` and `LSR`. The core dispatches `$0E`, `$6E`, and `$7E` to `JMP`
before it reaches the read-modify-write code.

| Memory | Direct | Indexed | Extended |
| --- | --- | --- | --- |
| `NEG` | `$00` 2/6 | `$60` 2/6 | `$70` 3/7 |
| `NEG` † | `$01` 2/6 | `$61` 2/6 | `$71` 3/7 |
| `XNC` † | `$02` 2/6 | `$62` 2/6 | `$72` 3/7 |
| `COM` | `$03` 2/6 | `$63` 2/6 | `$73` 3/7 |
| `LSR` | `$04` 2/6 | `$64` 2/6 | `$74` 3/7 |
| `LSR` † | `$05` 2/6 | `$65` 2/6 | `$75` 3/7 |
| `ROR` | `$06` 2/6 | `$66` 2/6 | `$76` 3/7 |
| `ASR` | `$07` 2/6 | `$67` 2/6 | `$77` 3/7 |
| `ASL` | `$08` 2/6 | `$68` 2/6 | `$78` 3/7 |
| `ROL` | `$09` 2/6 | `$69` 2/6 | `$79` 3/7 |
| `DEC` | `$0A` 2/6 | `$6A` 2/6 | `$7A` 3/7 |
| `XDEC` † | `$0B` 2/6 | `$6B` 2/6 | `$7B` 3/7 |
| `INC` | `$0C` 2/6 | `$6C` 2/6 | `$7C` 3/7 |
| `TST` | `$0D` 2/6 | `$6D` 2/6 | `$7D` 3/7 |
| `JMP` | `$0E` 2/3 | `$6E` 2/3 | `$7E` 3/4 |
| `CLR` | `$0F` 2/6 | `$6F` 2/6 | `$7F` 3/7 |

The accumulator forms use inherent addressing. At low digit `$E` the
core clears A or B and preserves carry.

| A | Opcode | B | Opcode |
| --- | --- | --- | --- |
| `NEGA` | `$40` 1/2 | `NEGB` | `$50` 1/2 |
| `NEGA` † | `$41` 1/2 | `NEGB` † | `$51` 1/2 |
| `XNCA` † | `$42` 1/2 | `XNCB` † | `$52` 1/2 |
| `COMA` | `$43` 1/2 | `COMB` | `$53` 1/2 |
| `LSRA` | `$44` 1/2 | `LSRB` | `$54` 1/2 |
| `LSRA` † | `$45` 1/2 | `LSRB` † | `$55` 1/2 |
| `RORA` | `$46` 1/2 | `RORB` | `$56` 1/2 |
| `ASRA` | `$47` 1/2 | `ASRB` | `$57` 1/2 |
| `ASLA` | `$48` 1/2 | `ASLB` | `$58` 1/2 |
| `ROLA` | `$49` 1/2 | `ROLB` | `$59` 1/2 |
| `DECA` | `$4A` 1/2 | `DECB` | `$5A` 1/2 |
| `XDECA` † | `$4B` 1/2 | `XDECB` † | `$5B` 1/2 |
| `INCA` | `$4C` 1/2 | `INCB` | `$5C` 1/2 |
| `TSTA` | `$4D` 1/2 | `TSTB` | `$5D` 1/2 |
| `XCLRA` † | `$4E` 1/2 | `XCLRB` † | `$5E` 1/2 |
| `CLRA` | `$4F` 1/2 | `CLRB` | `$5F` 1/2 |

You can see the difference between `XNC` and `NEG` by setting carry
before the instruction. `XNC` complements the operand when C is set
and negates it when C is clear. `XDEC` sets C if the original byte is
nonzero and clears it otherwise.
See `rmw_apply` in `alu.rs` for the flag updates.

### Control, branches, and register operations ($12–$3F)

The numbers in parentheses give the operand width in bits. Relative
offsets start at the next instruction. Every short branch
takes three cycles, including `BRN`, which fetches its offset and
falls through.

| Opcode | Mnemonic | Mode | Bytes | Cycles |
| --- | --- | --- | --- | --- |
| `$12` | `NOP` | Inherent | 1 | 2 |
| `$13` | `SYNC` | Inherent | 1 | 2 |
| `$16` | `LBRA` | Relative (16) | 3 | 5 |
| `$17` | `LBSR` | Relative (16) | 3 | 9 |
| `$19` | `DAA` | Inherent | 1 | 2 |
| `$1A` | `ORCC` | Immediate (8) | 2 | 3 |
| `$1C` | `ANDCC` | Immediate (8) | 2 | 3 |
| `$1D` | `SEX` | Inherent | 1 | 2 |
| `$1E` | `EXG` | Register pair | 2 | 8 |
| `$1F` | `TFR` | Register pair | 2 | 6 |
| `$20` | `BRA` | Relative (8) | 2 | 3 |
| `$21` | `BRN` | Relative (8) | 2 | 3 |
| `$22` | `BHI` | Relative (8) | 2 | 3 |
| `$23` | `BLS` | Relative (8) | 2 | 3 |
| `$24` | `BCC` | Relative (8) | 2 | 3 |
| `$25` | `BCS` | Relative (8) | 2 | 3 |
| `$26` | `BNE` | Relative (8) | 2 | 3 |
| `$27` | `BEQ` | Relative (8) | 2 | 3 |
| `$28` | `BVC` | Relative (8) | 2 | 3 |
| `$29` | `BVS` | Relative (8) | 2 | 3 |
| `$2A` | `BPL` | Relative (8) | 2 | 3 |
| `$2B` | `BMI` | Relative (8) | 2 | 3 |
| `$2C` | `BGE` | Relative (8) | 2 | 3 |
| `$2D` | `BLT` | Relative (8) | 2 | 3 |
| `$2E` | `BGT` | Relative (8) | 2 | 3 |
| `$2F` | `BLE` | Relative (8) | 2 | 3 |
| `$30` | `LEAX` | Indexed | 2 | 4 |
| `$31` | `LEAY` | Indexed | 2 | 4 |
| `$32` | `LEAS` | Indexed | 2 | 4 |
| `$33` | `LEAU` | Indexed | 2 | 4 |
| `$34` | `PSHS` | S stack mask | 2 | 5+n |
| `$35` | `PULS` | S stack mask | 2 | 5+n |
| `$36` | `PSHU` | U stack mask | 2 | 5+n |
| `$37` | `PULU` | U stack mask | 2 | 5+n |
| `$39` | `RTS` | Inherent | 1 | 5 |
| `$3A` | `ABX` | Inherent | 1 | 3 |
| `$3B` | `RTI` | Inherent | 1 | 6 or 15 |
| `$3C` | `CWAI` | Immediate (8) | 2 | 16 |
| `$3D` | `MUL` | Inherent | 1 | 11 |
| `$3F` | `SWI` | Inherent | 1 | 19 |

### Arithmetic, loads, stores, and calls ($80–$BF)

Immediate addressing takes the operand from the instruction stream.
Direct uses DP and a one-byte address, and extended supplies the full
address. Opcode `$8D` breaks the pattern. It takes an 8-bit relative
offset and calls a subroutine.

| Opcode | Mnemonic | Mode | Bytes | Cycles |
| --- | --- | --- | --- | --- |
| `$8D` | `BSR` | Relative (8) | 2 | 7 |

The `JSR` row gives the other three subroutine calls in this group.

| Mnemonic | Immediate | Direct | Indexed | Extended |
| --- | --- | --- | --- | --- |
| `SUBA` | `$80` 2/2 | `$90` 2/4 | `$A0` 2/4 | `$B0` 3/5 |
| `CMPA` | `$81` 2/2 | `$91` 2/4 | `$A1` 2/4 | `$B1` 3/5 |
| `SBCA` | `$82` 2/2 | `$92` 2/4 | `$A2` 2/4 | `$B2` 3/5 |
| `SUBD` | `$83` 3/4 | `$93` 2/6 | `$A3` 2/6 | `$B3` 3/7 |
| `ANDA` | `$84` 2/2 | `$94` 2/4 | `$A4` 2/4 | `$B4` 3/5 |
| `BITA` | `$85` 2/2 | `$95` 2/4 | `$A5` 2/4 | `$B5` 3/5 |
| `LDA` | `$86` 2/2 | `$96` 2/4 | `$A6` 2/4 | `$B6` 3/5 |
| `EORA` | `$88` 2/2 | `$98` 2/4 | `$A8` 2/4 | `$B8` 3/5 |
| `ADCA` | `$89` 2/2 | `$99` 2/4 | `$A9` 2/4 | `$B9` 3/5 |
| `ORA` | `$8A` 2/2 | `$9A` 2/4 | `$AA` 2/4 | `$BA` 3/5 |
| `ADDA` | `$8B` 2/2 | `$9B` 2/4 | `$AB` 2/4 | `$BB` 3/5 |
| `CMPX` | `$8C` 3/4 | `$9C` 2/6 | `$AC` 2/6 | `$BC` 3/7 |
| `LDX` | `$8E` 3/3 | `$9E` 2/5 | `$AE` 2/5 | `$BE` 3/6 |
| `STA` | — | `$97` 2/4 | `$A7` 2/4 | `$B7` 3/5 |
| `JSR` | — | `$9D` 2/7 | `$AD` 2/7 | `$BD` 3/8 |
| `STX` | — | `$9F` 2/5 | `$AF` 2/5 | `$BF` 3/6 |

### Arithmetic, loads, and stores ($C0–$FF)

| Mnemonic | Immediate | Direct | Indexed | Extended |
| --- | --- | --- | --- | --- |
| `SUBB` | `$C0` 2/2 | `$D0` 2/4 | `$E0` 2/4 | `$F0` 3/5 |
| `CMPB` | `$C1` 2/2 | `$D1` 2/4 | `$E1` 2/4 | `$F1` 3/5 |
| `SBCB` | `$C2` 2/2 | `$D2` 2/4 | `$E2` 2/4 | `$F2` 3/5 |
| `ADDD` | `$C3` 3/4 | `$D3` 2/6 | `$E3` 2/6 | `$F3` 3/7 |
| `ANDB` | `$C4` 2/2 | `$D4` 2/4 | `$E4` 2/4 | `$F4` 3/5 |
| `BITB` | `$C5` 2/2 | `$D5` 2/4 | `$E5` 2/4 | `$F5` 3/5 |
| `LDB` | `$C6` 2/2 | `$D6` 2/4 | `$E6` 2/4 | `$F6` 3/5 |
| `EORB` | `$C8` 2/2 | `$D8` 2/4 | `$E8` 2/4 | `$F8` 3/5 |
| `ADCB` | `$C9` 2/2 | `$D9` 2/4 | `$E9` 2/4 | `$F9` 3/5 |
| `ORB` | `$CA` 2/2 | `$DA` 2/4 | `$EA` 2/4 | `$FA` 3/5 |
| `ADDB` | `$CB` 2/2 | `$DB` 2/4 | `$EB` 2/4 | `$FB` 3/5 |
| `LDD` | `$CC` 3/3 | `$DC` 2/5 | `$EC` 2/5 | `$FC` 3/6 |
| `LDU` | `$CE` 3/3 | `$DE` 2/5 | `$EE` 2/5 | `$FE` 3/6 |
| `STB` | — | `$D7` 2/4 | `$E7` 2/4 | `$F7` 3/5 |
| `STD` | — | `$DD` 2/5 | `$ED` 2/5 | `$FD` 3/6 |
| `STU` | — | `$DF` 2/5 | `$EF` 2/5 | `$FF` 3/6 |

## Page `$10`

Each opcode here follows `$10`.
The long branches use 16-bit relative offsets. They cost five cycles
on fall-through and six when taken. `LBRN` always falls through.
The unconditional `LBRA` has its own base opcode, `$16`. The pair
`$10 $20` takes the illegal-opcode path.

| Second byte | Mnemonic | Mode | Bytes | Cycles |
| --- | --- | --- | --- | --- |
| `$21` | `LBRN` | Relative (16) | 4 | 5 |
| `$22` | `LBHI` | Relative (16) | 4 | 5 or 6 |
| `$23` | `LBLS` | Relative (16) | 4 | 5 or 6 |
| `$24` | `LBCC` | Relative (16) | 4 | 5 or 6 |
| `$25` | `LBCS` | Relative (16) | 4 | 5 or 6 |
| `$26` | `LBNE` | Relative (16) | 4 | 5 or 6 |
| `$27` | `LBEQ` | Relative (16) | 4 | 5 or 6 |
| `$28` | `LBVC` | Relative (16) | 4 | 5 or 6 |
| `$29` | `LBVS` | Relative (16) | 4 | 5 or 6 |
| `$2A` | `LBPL` | Relative (16) | 4 | 5 or 6 |
| `$2B` | `LBMI` | Relative (16) | 4 | 5 or 6 |
| `$2C` | `LBGE` | Relative (16) | 4 | 5 or 6 |
| `$2D` | `LBLT` | Relative (16) | 4 | 5 or 6 |
| `$2E` | `LBGT` | Relative (16) | 4 | 5 or 6 |
| `$2F` | `LBLE` | Relative (16) | 4 | 5 or 6 |
| `$3F` | `SWI2` | Inherent | 2 | 20 |

| Mnemonic | Immediate | Direct | Indexed | Extended |
| --- | --- | --- | --- | --- |
| `CMPD` | `$83` 4/5 | `$93` 3/7 | `$A3` 3/7 | `$B3` 4/8 |
| `CMPY` | `$8C` 4/5 | `$9C` 3/7 | `$AC` 3/7 | `$BC` 4/8 |
| `LDY` | `$8E` 4/4 | `$9E` 3/6 | `$AE` 3/6 | `$BE` 4/7 |
| `STY` | — | `$9F` 3/6 | `$AF` 3/6 | `$BF` 4/7 |
| `LDS` | `$CE` 4/4 | `$DE` 3/6 | `$EE` 3/6 | `$FE` 4/7 |
| `STS` | — | `$DF` 3/6 | `$EF` 3/6 | `$FF` 4/7 |

For example, `$10 $AE $89 $01 $00` is `LDY 256,X`. The indexed entry
gives 3/6 including the prefix. Postbyte `$89` adds two bytes and four
cycles, for five bytes and ten cycles.

## Page `$11`

The byte after `$11` selects the software interrupt or a comparison with
U or S. The four bytes of `$11 $83 $00 $10` compare U with `$0010` in
five cycles.

| Second byte | Mnemonic | Mode | Bytes | Cycles |
| --- | --- | --- | --- | --- |
| `$3F` | `SWI3` | Inherent | 2 | 20 |

| Mnemonic | Immediate | Direct | Indexed | Extended |
| --- | --- | --- | --- | --- |
| `CMPU` | `$83` 4/5 | `$93` 3/7 | `$A3` 3/7 | `$B3` 4/8 |
| `CMPS` | `$8C` 4/5 | `$9C` 3/7 | `$AC` 3/7 | `$BC` 4/8 |

## Undecoded opcodes

The disassembler prints `???` for each remaining case. The core charges
two cycles for the whole instruction. You can use the length to find
the next opcode even when the trace runs through data.

| Page | Undecoded byte | Bytes | Cycles |
| --- | --- | --- | --- |
| Base | `$14`, `$15`, `$18`, `$1B`, `$38`, `$3E`, `$87`, `$8F`, `$C7`, `$CD`, `$CF` | 1 | 2 |
| `$10` | Any unlisted second byte on this page | 2 | 2 |
| `$11` | Any unlisted second byte on this page | 2 | 2 |
