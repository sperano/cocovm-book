# The Address Space: SAM and the GIME MMU

The MC6809E puts sixteen address lines on its bus. At any instant it can name
one of 65,536 locations, from `$0000` through `$FFFF`. That sounds like a
complete description of memory until a CoCo 3 contains 512K—or 2 MB—and a
program at `$2000` asks which physical byte it is actually touching. The same
question appears on an earlier machine for a different reason: a 64K CoCo 2
must fit RAM, two BASIC ROMs, a cartridge, device registers, and interrupt
vectors into the same 64K view.

You can observe the answer when software changes one register and the bytes at
an address apparently change. Nothing has moved. The hardware has changed
which storage responds. That distinction is the center of this chapter: a
*logical address* is the number issued by the CPU, while a *physical address*
identifies a byte in installed RAM. ROM and I/O complicate the path further
because they can answer a logical address before RAM gets the chance.

The CoCo family has two answers to this routing problem. The CoCo 1 and 2 use
the MC6883 Synchronous Address Multiplexer, usually called the SAM. It collects
configuration bits through write-only strobe addresses and selects from a
small set of maps. The CoCo 3's GIME contains a memory-management unit (MMU)
that maps eight logical 8K slots to physical 8K blocks. CoCoVM keeps both
decoders concrete and chooses between them once per bus access. By the end of
the chapter, you will be able to follow any CPU address through that choice,
past ROM and I/O overlays, to the byte that answers.

## One 64K Window, Two Controllers

A mapping controller does not make the MC6809E's addresses wider. It adds
state beside the processor. Given the CPU's 16-bit address and the controller's
current state, it chooses a target. On a CoCo 1 or 2 that target may be RAM,
Extended Color BASIC ROM, Color BASIC ROM, cartridge ROM, I/O, or open bus. On
a CoCo 3 it may instead be a GIME register, a hardwired internal-ROM byte, a
ROM selected by INIT0, or a translated physical RAM byte.

The two designs suit different goals. The SAM's few memory controls are enough
to expose a ROM map, make all 64K writable, and select either half of 64K RAM
in the lower 32K window. Its other strobes configure video addressing and CPU
speed. The GIME preserves compatibility strobes but adds sixteen MMU registers:
eight slots for each of two tasks. A program can prepare a complete alternate
64K view and switch to it by changing one bit in INIT1.

Neither controller owns every address. The top page contains device selects,
and the vectors at `$FFE0`–`$FFFF` have special ROM wiring. This is why a useful
decoder is ordered, not merely a table of disjoint ranges. The first matching
rule wins.

## The MC6883 SAM

The SAM has no ordinary data register for its sixteen control bits. It assigns
each bit a pair of addresses from `$FFC0` through `$FFDF`. A write to the even
address clears the bit; a write to the following odd address sets it. The data
byte is irrelevant. Writing `$00` to `$FFDF` sets TY exactly as writing `$FF`
does. Reads do not return the latched state; they see open bus.

| Addresses | Bit or field | Meaning used by CoCoVM |
| --- | --- | --- |
| `$FFC0`–`$FFC5` | V0–V2 | VDG counter mode |
| `$FFC6`–`$FFD3` | F0–F6 | Display base in 512-byte units |
| `$FFD4`–`$FFD5` | P1 | Select the upper 32K RAM page in the low window |
| `$FFD6`–`$FFD7` | R0 | Address-dependent speed control on hardware |
| `$FFD8`–`$FFD9` | R1 | Unconditional double-speed control |
| `$FFDA`–`$FFDB` | M0 | Memory-size/video-address bit |
| `$FFDC`–`$FFDD` | M1 | Memory-size bit; CoCoVM's 64K proxy |
| `$FFDE`–`$FFDF` | TY | ROM map or all-RAM map |

Figure 7-1 separates the stable address regions from the parts that SAM state
can change. The fixed I/O and vector regions win over TY, while P1 affects only
the lower RAM window in the modeled 64K ROM map.

![The CoCo 1 and 2 memory map and the SAM strobes that change it](images/fig-07-01-sam-memory-map.svg)
*Figure 7-1. The CoCo 1 and 2 memory map and the SAM strobes that change it.*

CoCoVM turns the address pair convention into an index and a Boolean. The
compact `match` is also a useful audit of the order shown in the table.

```rust,ignore
pub fn write_strobe(&mut self, addr: u16) {
    if !(STROBE_BASE..=STROBE_LAST).contains(&addr) {
        return;
    }
    let index = (addr - STROBE_BASE) / 2;
    let set = (addr - STROBE_BASE) & 1 != 0;
    match index {
        0..=2 => set_bit(&mut self.v, index as u8, set),
        3..=9 => set_bit(&mut self.f, (index - 3) as u8, set),
        10 => self.p1 = set,
        11 => self.r0 = set,
        12 => self.r1 = set,
        13 => self.m0 = set,
        14 => self.m1 = set,
        15 => self.ty = set,
        _ => unreachable!("SAM strobe index {index} out of range"),
    }
}
```
*Listing 7-1. SAM control writes derive both the bit number and its new value from the address (crates/coco-core/src/sam.rs, lines 235–252).*

At power-up, TY is clear and the ROM map is active. CPU addresses
`$0000`–`$7FFF` select RAM. Extended Color BASIC occupies `$8000`–`$9FFF`,
Color BASIC occupies `$A000`–`$BFFF`, and the cartridge CTS* window occupies
`$C000`–`$FEFF`. The I/O decode interrupts that last range at `$FF00`. Finally,
`$FFE0`–`$FFFF` reads the top 32 bytes of Color BASIC ROM, corresponding to
`$BFE0`–`$BFFF`, so the processor can always fetch its hardware vectors.

P1 matters when TY is clear and CoCoVM considers the machine 64K. With P1
clear, logical `$0000`–`$7FFF` addresses physical RAM `$0000`–`$7FFF`. With P1
set, the same logical window addresses `$8000`–`$FFFF`; the implementation ORs
`$8000` into the RAM address. This gives software access to the RAM hidden by
ROM without removing the ROM view itself.

Setting TY selects the all-RAM map when M1 is also set. RAM then extends from
`$0000` through `$FEFF`; I/O and the vector mirror remain fixed. Unlike the
CoCo 3 path, writes to visible ROM in the SAM ROM map are discarded rather
than written into hidden RAM. The difference is intentional and tested.

These controls let a 64K program use memory that would otherwise be hidden.
Consider physical RAM at `$8123`. In the ROM map a CPU read from logical
`$8123` sees Extended BASIC, and a write is discarded. Set P1 and logical
`$0123` reaches that physical byte while the ROM remains visible at `$8123`.
Alternatively, set TY and logical `$8123` itself becomes RAM. P1 is then
irrelevant because the complete physical 64K is already exposed in place. The
two controls solve related problems in different ways: P1 provides a 32K
window; TY removes the ROM and cartridge selections.

The vector mirror demonstrates why all-RAM is not literally all 65,536
addresses. Suppose software has set M1 and TY, stored a byte at physical
`$BFFE`, and then reads `$FFFE` for the reset-vector high byte. The first access
uses RAM because `$BFFE` lies below the fixed page; the second still reads the
corresponding Color BASIC ROM byte. A write to `$FFFE` cannot alter either
location. Fixed vectors allow the processor to recover a ROM entry point even
while the ordinary ROM window is absent.

The original memory-size controls describe 4K, 16K, 32K, and 64K arrangements.
CoCoVM allocates those capacities, and a RAM target beyond the allocation reads
as `$FF` and drops writes. It does not mirror a 4K allocation repeatedly through
the lower 32K. The CPU decoder currently uses M1 as a 64K-or-not proxy for TY
and P1; it does not implement the full M0:M1 CPU decode. The video address mask
does distinguish 4K, 16K, and 64K using both bits.

This is an important boundary between emulation fact and hardware claim. The
code accurately states its present policy, including the omission. It does not
claim that a physical 4K CoCo leaves every higher RAM select electrically open
in exactly the same way.

### A Target Before a Device

`SAM::map` returns a `SAMTarget`, not a byte. That small intermediate type says
whether an address names RAM, either BASIC ROM half, cartridge ROM, ordinary
I/O, the CoCo Max upper-I/O window, or open bus. `sam_path.rs` then performs the
actual read or write. The separation makes it possible to test decoding without
also treating a PIA read, which can clear a flag, as a harmless lookup.

The order inside `map` matters. The vector mirror is checked first, then SAM
strobes, the cartridge upper-I/O carve-out, the open-bus region, and ordinary
I/O. Only after those fixed regions does TY choose between all-RAM and the ROM
map. A broad “all RAM through `$FFFF`” rule placed first would swallow the
registers that software needs to leave that mode.

```rust,ignore
pub fn map(&self, addr: u16) -> SAMTarget {
    // The vector mirror and $FF00+ fixed page win regardless of TY.
    if addr >= VECTOR_MIRROR_BASE {
        return SAMTarget::RomBas(BAS_MIRROR_OFFSET + (addr - VECTOR_MIRROR_BASE) as usize);
    }
    if addr >= STROBE_BASE {
        return SAMTarget::Io; // $FFC0-$FFDF: SAM control strobes.
    }
    if (COCOMAX_IO_BASE..=COCOMAX_IO_LAST).contains(&addr) {
        return SAMTarget::CartUpperIo; // $FF90-$FF97.
    }
    if (OPEN_BUS_BASE..=OPEN_BUS_LAST).contains(&addr) {
        return SAMTarget::OpenBus; // $FF7F-$FFBF (minus the carve-out above).
    }
    if addr >= IO_BASE {
        return SAMTarget::Io; // $FF00-$FF7E: PIA0/PIA1/cart SCS (+ extension).
    }
    if self.ty && self.is_64k() {
        // All-RAM mode extends the RAM decode through $FEFF.
        return SAMTarget::Ram(addr as usize);
    }
    match addr {
        0x0000..=0x7FFF => {
            // P1 only matters when TY=0 (this branch) and 64K: ORs $8000 into the RAM address.
            let ram_addr = if self.p1 && self.is_64k() {
                addr | 0x8000
            } else {
                addr
            };
            SAMTarget::Ram(ram_addr as usize)
        }
        EXT_ROM_BASE..=EXT_ROM_LAST => SAMTarget::RomExt((addr - EXT_ROM_BASE) as usize),
        BAS_ROM_BASE..=BAS_ROM_LAST => SAMTarget::RomBas((addr - BAS_ROM_BASE) as usize),
        CART_ROM_BASE..=CART_ROM_LAST => SAMTarget::Cart((addr - CART_ROM_BASE) as usize),
        _ => unreachable!("address {addr:#06x} not covered by the SAM decode"),
    }
}
```
*Listing 7-2. The SAM resolves fixed regions before its selectable RAM and ROM maps (crates/coco-core/src/sam.rs, lines 256–292).*

## Eight Slots into Physical Memory

The GIME's MMU divides the CPU's 64K logical space into eight 8K *slots*. Each
slot has a register containing an 8-bit physical *block* number. Bits 15–13 of
the CPU address select the slot; bits 12–0 are the offset within it. With the
MMU enabled, translation is

`physical = (block << 13) | (logical & $1FFF)`.

The eight registers at `$FFA0`–`$FFA7` form task 0. The eight at
`$FFA8`–`$FFAF` form task 1. INIT1 bit TR selects which task supplies mappings;
INIT0 bit MMUEN enables translation. Software can therefore build task 1 while
task 0 remains active, then change the entire logical view with one INIT1 write.
The registers are physical mapping state, not memory inside either mapped task,
so changing the active task does not hide the inactive task's register set.

![How the GIME turns a logical address into a physical RAM address](images/fig-07-02-mmu-translation.svg)
*Figure 7-2. How the GIME turns a logical address into a physical RAM address.*

For example, suppose task 0 slot 1 contains `$25` and the CPU accesses `$3456`.
The address lies in slot 1 because `$3456 >> 13` is 1, and its offset is
`$1456`. The physical result is `$25 × $2000 + $1456 = $4B456`. Every byte in
logical `$2000`–`$3FFF` follows the same block register while keeping its own
13-bit offset.

The implementation is nearly the equation written out. The derived fields in
INIT0 and INIT1 keep the hot translation path from repeatedly decoding bits.

```rust,ignore
pub fn translate(&self, addr: u16) -> usize {
    if self.mmu_enabled {
        let slot = (addr as usize >> BLOCK_SHIFT) & (SLOTS_PER_TASK - 1);
        let block = self.mmu[self.task][slot] as usize;
        (block << BLOCK_SHIFT) | (addr as usize & (BLOCK_SIZE - 1))
    } else {
        DISABLED_MMU_BASE | (addr as usize)
    }
}

pub fn write_init0(&mut self, val: u8) {
    self.init0 = val;
    self.mmu_enabled = val & init0::MMUEN != 0;
}

// ...

pub fn write_init1(&mut self, val: u8) {
    self.init1 = val;
    self.task = usize::from(val & init1::TR != 0);
}
```
*Listing 7-3. GIME translation selects one task and one 8K slot (crates/coco-core/src/gime.rs, lines 245–265).*

When MMUEN is clear, the GIME uses a fixed window at physical
`$70000`–`$7FFFF`: translation is `$70000 | logical`. `SystemBus::phys` then
masks the result with `ram.len() - 1`. Installed GIME memory sizes are powers of
two, so this makes unavailable high address bits wrap naturally. On a 128K
machine, for example, logical `$0000` in the disabled map lands at physical
`$10000`, the beginning of its top 64K.

The same mask applies to MMU-enabled translations. A block number whose high
bits exceed the installed capacity aliases into that capacity; there is no
separate valid-bank predicate in the pinned implementation. This differs from
the plain SAM policy, which bounds-checks and returns open bus. It also means
the emulator's current rule for 128K, 512K, 1 MB, and 2 MB can be stated in one
line: keep the low 17, 19, 20, or 21 physical-address bits, respectively.

| Installed RAM | Physical bytes | 8K blocks | Address bits retained |
| --- | ---: | ---: | ---: |
| 128K | 131,072 | 16 | 17 |
| 512K | 524,288 | 64 | 19 |
| 1 MB | 1,048,576 | 128 | 20 |
| 2 MB | 2,097,152 | 256 | 21 |

On a 512K machine, blocks `$00`, `$40`, `$80`, and `$C0` therefore select the
same installed 8K block in the current model. On a 2 MB machine they select
four different blocks. The MMU register contents do not change when the
machine size changes; `phys()` determines how many of their high bits reach
RAM. This is convenient for a power-of-two allocation, but it is also a
specific emulation policy. The design notes discuss a valid-bank predicate for
smaller machines, whereas the pinned code and its 128K test use masking. The
chapter follows the executable behavior.

Task maps are often described as though they were processes, but the hardware
offers no protection or scheduler. Both register sets are always writable, and
TR is only a selector. A monitor or operating system can treat task 0 as one
working set and task 1 as another, but any privileged meaning comes from
software convention. Nor does a task switch copy 64K: it changes which eight
block bytes participate in subsequent translations. Data remains in physical
RAM.

A useful way to reason about an update is to separate preparation from
activation. While task 0 is selected, software can write `$FFA8`–`$FFAF` to
construct task 1. Those writes are I/O accesses and therefore do not travel
through the active task's mappings. Once all eight slots are ready, setting TR
changes the source row for the next translated access. If the new slot that
contains the running instruction maps different code, the processor observes
that change immediately after the INIT1 write; there is no delayed commit.

### Write Eight Bits, Read Six

An MMU register stores all eight bits written to it. Those eight bits select
one of 256 blocks, enough for 2 MB of physical space. Reading the same register
through the I/O page returns only its low six bits: CoCoVM applies `$3F` to the
stored byte. Thus a write of `$FF` still selects block 255, but a following read
returns `$3F`.

This asymmetry looks like a contradiction only if a register read is assumed to
reveal its complete internal latch. The code comments trace the behavior to the
GIME references and describe the upper two read bits as unreliable bus
bleedover on most machines. The emulator chooses deterministic zeroes for those
bits. It does not model changing bus residue or a configurable fixed-readback
upgrade.

The practical rule is that software cannot discover a 2 MB mapping by reading
back those high bits. It must remember what it wrote. Translation uses the
stored byte, not the masked value returned by the register read, so blocks 64
through 255 remain usable.

## ROM Is an Overlay, with Exceptions

An MMU entry answers where RAM would be, but a CoCo 3 read can be intercepted by
ROM first. The SAM-compatible TY state chooses whether ROM is visible. With TY
clear, the ROM window begins at `$8000`; with TY set, ordinary addresses in that
window read translated RAM. INIT0 bits MC1:MC0 select the source of the visible
ROM:

| MC1:MC0 | `$8000`–`$BFFF` | `$C000`–`$FDFF` |
| --- | --- | --- |
| `%00` | 16K internal | 16K cartridge |
| `%01` | 16K internal | 16K cartridge |
| `%10` | 32K internal, lower half | 32K internal, upper half |
| `%11` | 32K cartridge, lower half | 32K cartridge, upper half |

![The four GIME ROM selections across the upper logical window](images/fig-07-03-rom-modes.svg)
*Figure 7-3. The four GIME ROM selections across the upper logical window.*

Two regions refuse to fit that table. INIT0 bit MC3 controls logical
`$FE00`–`$FEFF`. With MC3 set, `phys()` pins the page to physical
`$7FE00`–`$7FEFF` before applying the installed-memory mask, regardless of the
MMU. With MC3 clear, the page follows the normal map: ROM when ROM is enabled,
or translated RAM in all-RAM mode. CoCoVM's comments record why the ROM case
matters: a cartridge can keep data in the final `$200` bytes of its image even
though its normal CTS* window ends at `$FDFF`.

The second exception is absolute. Reads at `$FFE0`–`$FFFF` always come from
internal ROM. They ignore the MMU, MC1:MC0, TY, installed cartridge, and the
ordinary I/O enable. Writes are dropped. The code comment cites the
real-hardware measurement by William Astle, also recorded in MAME, that settled
this behavior against a conflicting description. These 32 bytes include every
MC6809 hardware vector, so reset and interrupt entry retain a stable source
while software rearranges the rest of memory.

ROM overlay is asymmetric on the CoCo 3: a read in visible ROM returns ROM, but
a write below `$FFE0` reaches the translated RAM underneath. A program can
prepare hidden RAM and reveal it by setting TY without changing the mapping.
This is not how the plain SAM path behaves; there, writes to the visible ROM
map are discarded. Treating both variants as one generic “ROM” device would
erase this machine-visible difference.

The same logical address can consequently have separate read and write
destinations. With ROM visible and an MMU entry mapping slot 4 to block `$12`,
a read at `$8123` comes from internal or cartridge ROM according to MC1:MC0. A
write at `$8123` goes to physical `$24123`: block `$12` shifted by 13 bits,
plus offset `$0123`. Set TY, and a later read at `$8123` reveals that RAM byte.
The mapping did not change; only the read overlay stopped winning.

This gives a practical test for decoder organization. If an implementation
represents each logical address with one target, it cannot express the example
without special cases attached to that target. CoCoVM instead asks whether ROM
answers a read, while the write path independently asks where RAM lies. The
hardwired vector range is the one place where both directions agree that RAM
does not participate.

The predicates in `SystemBus` encode the two exceptions before the ordinary
window. Notice that `phys()` handles constant RAM, while `is_rom_window()`
decides only whether a read is overlaid.

```rust,ignore
fn phys(&self, addr: u16) -> usize {
    debug_assert!(self.ram.len().is_power_of_two());
    let ram_mask = self.ram.len() - 1;
    // ...
    if (CONSTANT_RAM_BASE..=CONSTANT_RAM_LAST).contains(&addr)
        && self.gime.init0 & gime::init0::MC3 != 0
    {
        return (CONSTANT_RAM_PHYS | (addr as usize & PAGE_OFFSET_MASK)) & ram_mask;
    }
    self.gime.translate(addr) & ram_mask
}

fn is_rom_window(&self, addr: u16) -> bool {
    if !self.gime.rom_enabled() {
        return false;
    }
    if (CONSTANT_RAM_BASE..=CONSTANT_RAM_LAST).contains(&addr) {
        return self.gime.init0 & gime::init0::MC3 == 0;
    }
    (ROM_WINDOW_BASE..CONSTANT_RAM_BASE).contains(&addr)
}
```
*Listing 7-4. Physical RAM masking and the ROM predicate give the `$FE00` page its special behavior (crates/coco-core/src/bus.rs, lines 248–271).*

## The I/O Page

Logical `$FF00`–`$FFFF` is commonly called the I/O page, but not every byte is
a device register and the final 32 bytes are the hardwired internal-ROM
exception. Figure 7-4 and the table below show the CoCo 3 decode. Many devices
appear again in later chapters; here the important point is which select wins.

![The CoCo 3 I/O page from PIA registers through hardwired vectors](images/fig-07-04-io-page.svg)
*Figure 7-4. The CoCo 3 I/O page from PIA registers through hardwired vectors.*

| Address | Target and read behavior |
| --- | --- |
| `$FF00`–`$FF1F` | PIA0, four registers mirrored through the range |
| `$FF20`–`$FF3F` | PIA1, four registers mirrored through the range |
| `$FF40`–`$FF5F` | Cartridge SCS*; MC2 clear reads `$00` and drops writes |
| `$FF60`–`$FF7E` | Cartridge extension, not gated by MC2 |
| `$FF7F` | Multi-Pak Interface control register |
| `$FF80`–`$FF86` | Virtual hard disk LRN, status/command, buffer, and select |
| `$FF87`–`$FF8F` | Unmapped; open bus `$FF` |
| `$FF90`–`$FF93` | INIT0, INIT1, IRQ status/enable, FIRQ status/enable |
| `$FF94`–`$FF9F` | Timer and video controls; modeled reads return `$00` |
| `$FFA0`–`$FFAF` | Two sets of eight MMU registers; reads mask with `$3F` |
| `$FFB0`–`$FFBF` | Six-bit palette registers |
| `$FFC0`–`$FFDF` | SAM compatibility strobes; reads are open bus `$FF` |
| `$FFE0`–`$FFFF` | Internal ROM and hardware vectors; writes dropped |

PIA0 and PIA1 each decode only the low two address bits, so their four
registers repeat eight times. Reads refresh the modeled input pins before
asking the PIA for its register value. That detail is why the bus cannot reduce
I/O to a byte array.

MC2 is a gate on the whole SCS* range, not a width selector. When closed, the
GIME path returns a hard zero and neither the cartridge nor the Becker port
sees a write. When open, the Becker status and data registers at `$FF41` and
`$FF42` intercept before ordinary cartridge dispatch. The extension at
`$FF60`–`$FF7E` and the MPI control register at `$FF7F` sit outside that gate.
The plain SAM path has no MC2 and dispatches its cartridge range ungated.

Most unmapped CoCoVM I/O reads return `$FF`, the chosen open-bus value. The
closed SCS* gate's `$00` is deliberately different. The GIME timer and video
register range returns zero because those registers are modeled as write-only;
reserved writes are ignored. `$FF86`, the VHD select register, also reads open
bus even though writes select a virtual unit.

The read match makes these distinctions visible without spreading address
literals through device implementations.

```rust,ignore
pub(super) fn io_read(&mut self, addr: u16) -> u8 {
    match addr {
        IO_BASE..=PIA0_LAST => {
            // Refresh port A's input pins (keyboard rows + joystick) before the PIA read.
            let reg = (addr & 0x03) as u8;
            self.pia0.a.input = self.pia0_pa_read(reg);
            self.pia0.read(reg)
        }
        PIA1_BASE..=PIA1_LAST => {
            self.pia1.a.input = self.pia1_pa_pins();
            self.pia1.b.input = self.pia1_pb_pins();
            self.pia1.read((addr & 0x03) as u8)
        }
        SCS_BASE..=SCS_LAST => self.read_scs(addr),
        CART_EXT_BASE..=CART_EXT_LAST => self.cart.read(addr),
        MPI_CONTROL_REG => self.cart.control_read(),
        // ...
        INIT0_REG => self.gime.init0,
        INIT1_REG => self.gime.init1,
        IRQENR_REG => self.gime.read_irq_status(),
        FIRQENR_REG => self.gime.read_firq_status(),
        TIMER_MSB_REG..=GIME_LAST => 0, // timer/video regs are write-only on HW
        MMU_BASE..=MMU_LAST => {
            let (task, slot) = mmu_index(addr);
            self.gime.mmu[task][slot] & gime::MMU_READ_MASK
        }
        PALETTE_BASE..=PALETTE_LAST => self.gime.palette[(addr - PALETTE_BASE) as usize],
        _ => OPEN_BUS, // SAM-compat / spare / unmapped — TODO
    }
}
```
*Listing 7-5. The CoCo 3 I/O read decoder preserves mirrors, gates, masked registers, and open bus (crates/coco-core/src/bus/io.rs, lines 86–119).*

## One Branch into Two Buses

`SystemBus` contains the machine's RAM, ROM, SAM, GIME, PIAs, cartridge, and
other devices. It does not hide variant differences behind a trait object.
Instead, every CPU read makes one machine-variant comparison and enters either
the SAM path or the CoCo 3 path. Within the CoCo 3 path, checks run from the
most exceptional range to the most general.

![The ordered decisions made by SystemBus read](images/fig-07-05-systembus-read.svg)
*Figure 7-5. The ordered decisions made by `SystemBus::read`.*

The order is hardwired ROM, enabled I/O, visible ROM, then translated RAM. If
I/O is disabled, ordinary `$FF00`–`$FFDF` addresses can proceed to ROM or RAM,
but `$FFE0`–`$FFFF` still cannot. If all-RAM mode is active, the ROM predicate
falls through. If MC3 pins `$FE00`, the eventual physical translation catches
that page. Each condition answers one question.

```rust,ignore
fn read(&mut self, addr: u16) -> u8 {
    // A single null check keeps the hot path unchanged when no watchpoints
    // are installed.
    if self.watch.is_some() {
        self.note_watch(addr, crate::debug::WatchKind::Read);
    }
    // Branch once between the two concrete decode paths instead of using a
    // trait object.
    if self.variant != MachineVariant::Coco3 {
        return self.sam_read(addr);
    }
    // Hardwired to internal ROM ahead of I/O decode, ROM mapping, and MMU state.
    if addr >= HARDWIRED_ROM_BASE {
        return self.rom_read(addr);
    }
    if self.io_enabled && addr >= IO_BASE {
        return self.io_read(addr);
    }
    if self.is_rom_window(addr) {
        return self.rom_read(addr);
    }
    let p = self.phys(addr);
    self.ram[p]
}
```
*Listing 7-6. A read branches once by machine variant, then applies the CoCo 3 overlays in priority order (crates/coco-core/src/bus.rs, lines 300–323).*

Writes use a related but deliberately different sequence. They branch to
`sam_write` for the early machines, discard writes to `$FFE0` and above, route
enabled I/O, and otherwise write translated RAM. There is no ROM-window test:
that omission is the write-through-under-ROM behavior.

The debugger's `peek` operation is the side-effect-free twin of `read`. It
follows the same mapping, ROM, SCS-gate, and cartridge-selection decisions, but
uses device peek operations that do not acknowledge interrupts, consume input,
or otherwise change state. A debugger that used the mutating read path could
make the program behave differently merely by displaying memory.

This structure rejects two tempting alternatives. A single flat 64K byte array
cannot express task switches or PIA side effects. A giant precomputed table of
byte pointers cannot naturally represent ROM read/RAM write asymmetry or a
cartridge method call. The ordered decoder leaves those policies explicit and
keeps the common RAM case short.

## Five Addresses, Followed End to End

The decoder becomes easier to debug when each decision is written down. The
following cases use the pinned implementation's rules and show why starting
with “translate through the MMU” is often wrong.

First take a CoCo 2 read from `$A123` after reset. The variant branch chooses
the SAM path. `$A123` is below every fixed `$FFxx` range, TY is clear, and it is
outside the lower RAM window. `SAM::map` therefore returns `RomBas($0123)`.
`sam_read` adds the Color BASIC half's `$2000` image offset and reads ROM image
byte `$2123`. Installed RAM size and P1 do not participate. If the access is a
write, the same target is recognized as ROM and the byte is dropped.

Now set M1, set P1, and access logical `$0123` on that CoCo 2. The address again
misses all fixed ranges, but it lies in `$0000`–`$7FFF`. Because TY remains
clear and the model considers M1 a 64K configuration, the map ORs `$8000` into
the address and returns `Ram($8123)`. `sam_read` checks `$8123` against the
allocated RAM length. A 64K allocation supplies the byte. A smaller allocation
would return open bus rather than mask the address downward.

For a CoCo 3 RAM example, enable the MMU, select task 1, place `$A6` in task 1
slot 2, choose all-RAM mode, and read `$5234`. The hardwired-vector and I/O
checks fail because the address is below `$FF00`; the ROM check fails because
TY selected RAM. Bits 15–13 select slot 2 and the offset is `$1234`, so the raw
physical address is `$14D234`. On a 2 MB machine that address is used unchanged.
On a 512K machine the mask keeps the low 19 bits, producing `$4D234`. The high
bits of `$A6` were stored even though reading the register itself would report
only `$26`.

Next read `$C123` on a CoCo 3 with ROM enabled and MC1:MC0 equal to `%00`. The
address is neither hardwired ROM nor I/O. The ROM predicate succeeds before
translation, and `rom_is_external` chooses the cartridge because `$C123` is in
the upper 16K half. If no cartridge supplies a byte, the cartridge's empty-slot
behavior determines the result; the internal ROM does not silently fill the
window. Change the access to a write and the ROM predicate is absent. The byte
goes to the physical RAM selected by the active task's slot 6 mapping. A later
TY change can reveal it.

Finally read `$FF42`, the Becker data address. On a CoCo 3, `$FFE0` hardwired
ROM does not match, but enabled I/O does. The I/O match sends `$FF42` to the
SCS* helper. With MC2 clear the helper returns `$00` immediately, so neither
the Becker port nor a cartridge sees the transaction. With MC2 set, the Becker
intercept gets first refusal; if enabled, its data register answers ahead of
the cartridge. On a CoCo 1 or 2 there is no MC2 gate: the SAM I/O sub-decoder
checks the Becker intercept and then the cartridge range directly.

These walks also suggest a debugging discipline. Record the logical address,
read or write direction, machine variant, and relevant latch bits before
looking at memory contents. Identify the first winning range, then compute a
physical address only if the access actually reaches RAM. A dump of physical
RAM cannot explain a ROM or device read, and an MMU calculation cannot explain
an access intercepted by I/O.

## Verifying the Map

Address decoding failures often look like CPU failures. A wrong reset vector
sends the processor to nonsense; a wrong MMU block corrupts code far from the
register write; an I/O range claimed too broadly makes a peripheral vanish.
CoCoVM therefore tests boundaries and asymmetries, not only representative
middle addresses.

`crates/coco-core/tests/sam.rs` writes the strobe pairs with different data
bytes to prove the address, not the data, controls the latch. It checks the
Extended BASIC and Color BASIC halves, TY all-RAM through `$FEFF`, P1 banking,
the permanent vector mirror, open bus, cartridge extension dispatch, speed
bits, and a 4K allocation's out-of-range behavior. The last test distinguishes
truncation from mirroring: `$1000` reads `$FF` and ignores a write.

`crates/coco-core/tests/bus_map.rs` uses a synthetic ROM whose bytes reveal
their offsets. Tests show that `$8000` starts at ROM offset zero, `$FF90` is an
I/O register rather than ROM, and `$FFE0`–`$FFFF` stays internal under external
ROM and all-RAM selections. Separate cases exercise the MC=%00, %10, and %11
combinations, the MC3 page, write-through beneath ROM, and the closed MC2 gate.
Translation tests prove the disabled `$70000` window, 128K masking, both tasks,
and a chosen 8K block. The MMU readback test writes `$FF`, inspects the stored
`$FF`, then expects `$3F` from the bus.

These tests use exact values because several wrong models produce plausible
nonzero bytes. Checking only that a ROM read succeeds would not distinguish
internal ROM from a cartridge. Checking only that RAM changes would not prove
which block changed. The marked ROM and direct physical-RAM assertions make
the selected source observable.

Two SAM gaps remain explicit at the pinned commit. The CPU map does not fully
decode M0:M1 for 4K, 16K, 32K, and 64K arrangements; M1 stands in for the 64K
condition used by TY and P1. R0 is modeled as selecting fast CPU operation
everywhere, while physical hardware makes its speed address-dependent—ROM fast
and RAM slow. The comment notes that this simplification matches MAME. Tests
lock down the current behavior without presenting either gap as completed
hardware emulation.

There is also a deliberate limit in MMU readback fidelity. CoCoVM returns zero
for the unreliable upper two bits rather than modeling bus bleedover. The
write-eight/read-six contract and 2 MB translation work, but the electrical
value of those read bits is not reproduced.

## Following an Address Home

The original puzzle now has a mechanical answer. Start with the machine
variant. On a CoCo 1 or 2, let `SAM::map` resolve fixed regions before TY and
P1, then let the selected target perform the access. On a CoCo 3, check the
hardwired vectors, enabled I/O, and ROM overlay in that order; only then choose
the active MMU task, slot, block, and installed-memory mask. For a write, keep
the different ROM policies in view.

That procedure explains why two reads from `$2000` can reach different bytes,
why a write can change RAM while a read at the same address still shows ROM,
and why `$FFFE` remains dependable while almost everything below it moves. The
address bus supplies sixteen bits. The surrounding glue supplies the context.

Memory is only half of a bus transaction. Each access also consumes processor
cycles while video and peripherals advance. [Chapter 8, *Keeping Time*](ch08-keeping-time.md)
follows those cycles through scanlines, timers, and interrupts.
