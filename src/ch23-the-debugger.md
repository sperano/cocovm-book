# The Debugger

A breakpoint is useful only if stopping at it does not change the problem you
are trying to see. That sounds easy when the target is another process on a
modern operating system. It is harder inside a computer whose I/O registers
react to reads. Looking at a PIA port can clear an interrupt flag. Looking at a
GIME status register can acknowledge an interrupt. Looking at a cartridge
register may advance the device. A debugger that uses the CPU's ordinary read
path can cure the bug by observing it.

CoCoVM therefore treats observation as a separate operation. Its debugger can
disassemble code, display logical memory, and inspect the stack without making
a bus access visible to the emulated machine. Breakpoints and watchpoints sit
outside the machine until a run begins. Stepping has explicit limits so a lost
return address cannot freeze the desktop. The same debug state belongs to the
window and to remote MCP clients, so there is one set of facts about where the
machine should stop.

By the end of this chapter, you will be able to follow a stop from the frontend
through the core, explain why memory inspection uses `peek` instead of `read`,
and choose among instruction steps, temporary breakpoints, watchpoints, and the
trace ring without changing the program by accident.

## A Workbench Beside the Screen

To open the debugger, build with the `debug-ui` Cargo feature. The release
packages omit the window. With the feature enabled, click **Debug** on the
VM toolbar or press `Command-D` on macOS or `Control-D` elsewhere. Closing
the window does not discard its breakpoints, watchpoints, or trace. Those
belong to the per-VM `DebuggerPanel`, not to an egui window frame.

CoCoVM asks egui for a separate native viewport so the workbench does not cover
the emulated display. A backend that cannot create immediate viewports falls
back to six floating windows over the main viewport. Either arrangement shows
the same panels:

- **Controls** runs and pauses the VM, performs the stepping commands, and owns
  the breakpoint list.
- **Registers** shows A, B, D, X, Y, U, S, PC, DP, the eight CC flags, the CPU
  cycle count, and the current scanline.
- **Disassembly** follows PC or a chosen address. A gutter checkbox adds a
  breakpoint; clicking the instruction selects the run-to-cursor target.
- **Memory** switches between the CPU's logical address space and raw physical
  RAM. It supplies the watchpoint list as well as a hex-and-ASCII view.
- **Stack** reads 16 words starting at S and disassembles the address in each
  word as a best-effort return-address hint.
- **Hardware** summarizes the GIME, MMU, both PIAs, and cartridge lines.

`TODO(screenshot): Build CoCoVM with debug-ui, pause a CoCo 3 at an enabled breakpoint, and capture the separate Debugger viewport at its default size with Controls, Registers, Disassembly, Memory, Stack, and Hardware all readable; keep the VM window visible behind it if the crop allows.`

*Figure 23-1. The debugger paused at a breakpoint with all six panels visible.*

The panels continue to redraw while the VM runs, but controls that mutate CPU
or memory state are disabled. This is more than a user-interface nicety. A
register edit between two host frames could affect several guest instructions
before the user sees the result. Pausing makes the edit and its consequence a
single, understandable action. Reads remain live because the frontend samples
them between fields.

The Registers panel routes a write to S through `MC6809::load_s` rather than
assigning the field directly. As [Chapter 4, *The MC6809 Programmer's Model*](ch04-the-mc6809-programmers-model.md)
explains, loading S arms the processor's NMI handling. A debugger edit must
preserve that architectural consequence. The Memory panel uses `Machine::poke`
for a logical edit so the current mapping and device decode still apply;
physical mode deliberately bypasses the MMU and writes the selected RAM byte.

## Looking Without Reading

The MC6809 `Bus` trait takes `&mut self` for a read because reads can change
hardware. The debugger needs a second contract: return what a device can safely
show without performing the read. `SystemBus::peek` takes `&self` and mirrors
the normal CoCo 1/2 or CoCo 3 address decode.

```rust,ignore
/// Read `addr` with no side effects. Routes identically to [`mc6809::Bus::read`].
pub fn peek(&self, addr: u16) -> u8 {
    if self.variant != MachineVariant::Coco3 {
        return self.sam_peek(addr);
    }
    if addr >= HARDWIRED_ROM_BASE {
        return self.rom_peek(addr);
    }
    if self.io_enabled && addr >= IO_BASE {
        return self.io_peek(addr);
    }
    if self.is_rom_window(addr) {
        return self.rom_peek(addr);
    }
    let p = self.phys(addr);
    self.ram[p]
}
```
*Listing 23-1. Side-effect-free inspection follows the same top-level decode as a CPU read (`crates/coco-core/src/bus/peek.rs`, lines 24–40).*

Pure RAM and ROM are straightforward. I/O needs a policy for each device. The
PIA's twin computes the port value from output, DDR, and input pins without
clearing the C1 or C2 interrupt flags. GIME IRQ and FIRQ status returns the
latched pending fields without acknowledging them. MMU and palette registers
return their stored values. Most cartridge I/O defaults to open bus because
inventing a value is safer than calling a mutating device method. Cartridges
that can answer safely implement their own `peek`, `rom_peek`, or
`peek_control`; the Multi-Pak preserves its selected-slot and broadcast rules
while delegating to those twins.

This contract does not claim that every displayed byte is what a destructive
hardware read would have returned. It claims that inspecting the byte cannot
change future execution. A write-only register or an unsafe cartridge port can
therefore appear as open bus. For the debugger, missing information is a more
honest result than a Heisenbug.

Disassembly calls the MC6809 disassembler with a closure over `bus.peek`.
Logical memory uses the same method for each byte, and the Stack panel peeks the
two bytes of every word before using more peeks for its hint. Physical-memory
mode reads the RAM allocation directly because its purpose is to bypass the
CPU's mapping. The Hardware panel likewise reads public, already-latched
fields; it does not pretend to perform CPU-visible register reads.

There is a second benefit to the separate path: a debugger peek never enters
the watchpoint hook. Looking at a watched location does not stop the VM or
increment its hit count. Watchpoints describe the guest's accesses, not the
observer's.

## Stopping Before the Instruction

A breakpoint is an address in the CPU's logical space, stored in a hash map.
Its record has an enabled flag and a 64-bit hit count. Disabling it preserves
the record and its count; removing it drops both. When the debugger reaches an
enabled entry, it stops before executing the instruction at that PC. The
Disassembly panel can therefore mark the line the CPU will execute next.

The run loop executes one CPU unit at a time through
`Machine::step_instruction`. A unit is normally one retired instruction, but a
cartridge can hold `HALT*` and consume a cycle without retiring one. After each
unit, the loop checks for a watch hit and a completed video field. The field
boundary matters because the frontend still owns presentation, input, audio,
and scheduling one field at a time.

```rust,ignore
fn run_loop(&mut self, m: &mut Machine, max_instructions: u64) -> (StopReason, u64) {
    for i in 0..max_instructions {
        let pc = m.cpu.pc;
        // Skip the breakpoint check on the first iteration so a resumed
        // run doesn't immediately re-trigger where it's parked.
        let stop_at_bp = i > 0 && matches!(self.breakpoints.get(&pc), Some(bp) if bp.enabled);
        if stop_at_bp {
            let bp = self.breakpoints.get_mut(&pc).expect("just matched above");
            bp.hits += 1;
            return (StopReason::Breakpoint(pc), i);
        }

        m.bus.clear_watch_hit();
        let snapshot = self.trace_enabled.then(|| TraceEntry::capture(&m.cpu));
        let event = m.step_instruction();
        if let (true, Some(entry)) =
            (matches!(event.kind, StepKind::Instruction { .. }), snapshot)
        {
            self.push_trace(entry);
        }

        if let Some(hit) = m.bus.take_watch_hit() {
            if let Some(wp) = self.watchpoints.get_mut(&hit.addr) {
                wp.hits += 1;
            }
            let reason = StopReason::Watchpoint {
                addr: hit.addr,
                kind: hit.kind,
            };
            return (reason, i + 1);
        }
        if event.field_complete {
            return (StopReason::FieldComplete, i + 1);
        }
    }
    (StopReason::Step, max_instructions)
}
```
*Listing 23-2. The run loop checks PC before execution and access results after it (`crates/coco-core/src/debug.rs`, lines 363–399, excerpted).*

The `i > 0` guard is the small detail that makes Continue work. A breakpoint
parks PC at its own address. If the next call checked that address before doing
anything, it would report the same stop forever. The first iteration is allowed
to execute from the parked address; later iterations resume normal breakpoint
checks. A breakpoint set at the current PC follows the same rule, so pressing
Run means advance rather than stop without moving.

`DebuggerPanel::run_field` translates a breakpoint or watchpoint result to
`false`. The application's field loop responds by clearing its ordinary
`running` flag—the same flag toggled by **Run** and **Pause**. There is no
parallel paused state for the debugger to reconcile with the toolbar. The stop
cause is retained separately only long enough for an MCP `run_until_break`
request to explain its reply.

## Watching an Access

A breakpoint answers “when does execution reach this instruction?” A
watchpoint answers “which instruction touches this logical address?” Each
watchpoint selects reads, writes, or both, and carries the same enabled flag and
hit counter as a breakpoint. Opcode and operand fetches count as reads because
the bus sees an address and a direction, not the CPU's reason for the access.

Keeping the full watchpoint map inside every bus read would make ordinary
execution pay for a feature that is usually unused. The debugger instead builds
a lean snapshot containing only enabled entries. It installs that table around
one debugged run and removes it on every return. An empty snapshot becomes
`None`, leaving only the bus's `Option` check on the common path.

![Configured watchpoints become an enabled-only table for one run; an empty table stays None, while a matching guest access records the first hit before the table is removed.](images/fig-23-02-watch-table-lifecycle.svg)
*Figure 23-2. The watch table exists on the bus only around a debugger run.*

```rust,ignore
pub fn run_until_counted(
    &mut self,
    m: &mut Machine,
    max_instructions: u64,
) -> (StopReason, u64) {
    m.bus.install_watches(self.watch_table());
    let result = self.run_loop(m, max_instructions);
    m.bus.uninstall_watches();
    result
}
```
*Listing 23-3. A run lends the bus an enabled-only watch table and takes it back on return (`crates/coco-core/src/debug.rs`, lines 352–361).*

Before each CPU unit, the loop clears the previous hit. `SystemBus::read` and
`write` first test whether the option is present; only then do they look up the
address and direction. `note_watch` keeps the first matching access within the
unit. This choice makes a stop reproducible when one instruction touches the
same watched range several times. The instruction completes, then the debugger
reports that first access and increments the corresponding watchpoint's count.
Look at PC after a watchpoint fires. It tells you where the processor
will go next. A call may already have taken it a long way
from the instruction that touched the address. To find that instruction,
use the MCP tools. Enable tracing with `set_trace` before you run and call `get_trace` with
`count` set to 1 when you stop.

The Memory panel highlights enabled logical watchpoints and lists their
directions and hit counts. Physical RAM has no watchpoint gutter because the
hook receives the CPU's 16-bit logical address before MMU translation. If two
logical pages map the same physical block, watching one does not silently watch
the other.

## One Instruction, One Call, or One Line

Stopping the VM enables six motion commands. They do not all mean “execute one
instruction.” Each encodes a useful debugging question.

**Step In** calls `step_instruction` until a real instruction retires, skipping
`HALT*` cycles. **Step Field** runs the existing machine field loop once. **Step
Scanline** advances until the scanline changes or the field wraps. These are
direct operations under the user's control, so they ignore configured
breakpoints.

**Step Over** first disassembles the current instruction through `peek`. For
`JSR`, `BSR`, or `LBSR`, it calculates the address immediately after the call
and runs to a temporary breakpoint there. Any other opcode falls back to Step
In. **Run to Cursor** uses the same temporary-breakpoint mechanism for the
selected disassembly row. If the user already has a breakpoint at the target,
the debugger leaves it in place; otherwise it removes its temporary entry when
the run ends.

**Step Out** records S, then steps until a retired instruction leaves S above
that starting value. An `RTS` normally pops the return address and produces
exactly that change. The method is intentionally heuristic: it does not decode
stack frames, and it does not stop early for a configured breakpoint or
watchpoint inside the callee.

Every path is bounded. A direct step may try at most 2,000,000 CPU units.
Temporary-breakpoint runs chain at most 1,000 calls to a 200,000-unit core
budget, returning through field boundaries between calls. These are safety
limits, not timing claims about the CoCo. Their job is to return control to the
desktop when a cartridge holds `HALT*`, a callee never returns, or the cursor
address is unreachable.

Temporary breakpoints also expose a useful distinction. The core's
`run_until` stops at each field boundary so the normal frontend can present the
field. The panel's temporary run deliberately chains across those boundaries
until a breakpoint or watchpoint fires, or the safety cap ends the search. The
core remains a field-aware machine; the user command decides whether a field is
the requested stopping point.

## The Last 1,024 Instructions

Breakpoints are excellent when you know where to stop. The trace ring helps
when the interesting question is how the CPU arrived there. Tracing is off by
default because capturing nine registers for every retired instruction has a
cost. When enabled, the debugger snapshots PC, A, B, X, Y, U, S, DP, and CC
before each instruction. `HALT*` cycles produce no entry because no instruction
retired.

The default ring capacity is 1,024 entries. Once full, it removes the oldest
entry before appending a new one. The bounded ring can remain enabled without
growing for the length of a session, while a stop still leaves the most recent
path in order from oldest to newest.

```rust,ignore
/// Export the trace ring as text in `examples/trace.rs`'s format — one line
/// per retired instruction — for MAME trace-diffing.
pub fn export_trace(&self) -> String {
    let mut out = String::new();
    for entry in &self.trace {
        out.push_str(&entry.format());
        out.push('\n');
    }
    out
}

// ...

fn push_trace(&mut self, entry: TraceEntry) {
    if self.trace.len() == self.trace_cap {
        self.trace.pop_front();
    }
    self.trace.push_back(entry);
}
```
*Listing 23-4. Trace export uses the same line format as the standalone comparison tool (`crates/coco-core/src/debug.rs`, lines 316–337, excerpted).*

Each exported line begins with PC and then prints the eight remaining register
values in a fixed hexadecimal layout. It matches the `examples/trace.rs`
format used for MAME trace comparisons, so the interactive debugger and the
verification tool do not create competing dialects. The MCP `get_trace` tool
returns a requested suffix of the same ring, while `set_trace` enables,
disables, or clears it. The pinned debugger window has no separate Trace panel;
remote access is the frontend surface for retrieving entries.

## Hardware Without Register Reads

The Hardware panel answers a different class of question from a hex dump. It
decodes INIT0 into COCO, MMUEN, IEN, FEN, and the four memory-control bits;
shows INIT1's timer source and task select; and places IRQ and FIRQ enable masks
beside their pending masks. It also reports timer reload and count values, both
MMU task maps, and the active task.

For each PIA, the panel separates output latch, DDR, control register, input
latch, and C1 flag for ports A and B. That separation matters when a port byte
looks wrong: the value driven on an output pin is not the same thing as the
latched input. The final line shows whether `HALT*` is asserted, whether `CART*` is
tied to Q, and whether a cartridge NMI is pending.

`TODO(screenshot): Build CoCoVM with debug-ui, run a CoCo 3 configuration with a cartridge attached, and capture the Hardware panel expanded far enough to show the video summary, INIT0 and INIT1 decodes, IRQ/FIRQ and timer rows, both MMU tasks, both PIA tables, and the cartridge-line row.`

*Figure 23-3. The Hardware panel decodes the GIME, MMU, PIAs, and cartridge lines without performing bus reads.*

This panel reads already-owned fields and `video_mode_summary`; it is not a
register editor. Editing a pending interrupt bit or a derived cartridge line
would require semantics beyond writing the value printed on screen. Keeping the
panel read-only avoids implying that every internal latch has a CPU-visible
write operation.

## One Debugger, Two Surfaces

[Chapter 24, *Driving the Machine from Outside: The MCP Server*](ch24-the-mcp-server.md) adds remote tools, but their debug state is not a second debugger.
`DebuggerPanel` owns one core `Debugger`. The window edits it directly, and the
MCP handlers borrow the same object through accessors. A breakpoint created by
`set_breakpoint` appears in the Disassembly and Controls panels. A watchpoint
created in Memory can stop `run_until_break`. Trace enablement and entries are
shared in the same way.

```rust,ignore
/// The debugger core the window drives.
pub(crate) fn core(&self) -> &Debugger {
    &self.core
}

/// The debugger core, to edit breakpoints, watchpoints and tracing.
pub(crate) fn core_mut(&mut self) -> &mut Debugger {
    &mut self.core
}

/// Begin a `run_until_break`: stop after `max_fields` completed fields
/// or `max_steps` CPU steps, whichever comes first, unless a breakpoint
/// or watchpoint stops it sooner. Forgets the previous stop. Refused
/// while another one is in progress.
pub(crate) fn start_break_run(
    &mut self,
    max_fields: u32,
    max_steps: Option<u64>,
) -> Result<(), &'static str> {
    if self.break_run.is_some() {
        return Err(BREAK_RUN_BUSY_ERROR);
    }
    self.last_stop = None;
    self.break_run = Some(BreakRun {
        steps_left: max_steps,
        fields_left: max_fields,
    });
    Ok(())
}
```
*Listing 23-5. MCP borrows the panel's debugger and adds bounded remote-run state around it (`crates/coco-egui/src/debugger/remote.rs`, lines 24–52, excerpted).*

A remote run has limits that an interactive Continue does not need: a field
count and an optional CPU-unit count. The next core call is shortened when
fewer than 200,000 units remain, so an instruction limit ends exactly rather
than one chunk late. A second `run_until_break` is refused while the first is
active. The reply reports a breakpoint, watchpoint, field limit, instruction
limit, or another pause and leaves the VM paused for inspection.

Remote register reads and disassembly work while the VM runs because they
sample between frames and use `peek`. Register writes and remote stepping are
refused until the caller explicitly pauses the VM. Like the window's Step In,
the MCP `step` command ignores breakpoints. This division gives local and
remote users the same mutation rule even though their controls look different.

## Evidence and Boundaries

The debugger tests use a real CoCo 3 ROM when the test assets are available.
They drive a field once through `Machine::run_field` and once through repeated
`step_instruction` calls, then compare the CPU state and framebuffer. Another
test runs the Debugger panel with no stops beside the ordinary field path and
compares PC and cycle count. Together these tests check that inserting the
instruction boundary and debugger driver does not alter an uninterrupted run.

The stop mechanisms have focused tests as well. A probe finds a reachable
cold-start PC, then verifies that a breakpoint parks before it and increments
the exact hit counter. Resume from a parked breakpoint must advance. A write
watchpoint on the text-screen base trips while BASIC clears the display, while
a write-only watch ignores a read. The bus test confirms that the first of two
matching writes is retained and that an empty watch table restores the `None`
path.

Side-effect-free observation is tested at the boundary where it matters. The
test latches a PIA C1 interrupt flag, peeks twice, and confirms the flag remains
set; an ordinary `read` then clears it. Separate assertions compare `peek` and
`read` in pure RAM and ROM regions. Cartridge implementations add their own
side-effect tests when they expose more than open bus.

The trace tests use a four-entry ring, execute more instructions than it can
hold, and require exactly four formatted lines. A constructed register file
then checks the complete text of one line byte for byte. Frontend tests cover
address parsing, Step In, Step Over's non-call fallback, Step Scanline, and the
remote field and instruction budgets.

Those tests also mark the edge of the promise. Step Over recognizes three call
mnemonics rather than proving control flow. Step Out watches S rather than
unwinding a typed stack. A cartridge whose safe twin returns open bus remains
opaque. The Hardware panel shows the MC6809-facing machine and only inspects the
Sound/Speech Cartridge's TMS7040 through that cartridge's separate facilities.
These are explicit limits, not invitations to make a destructive read for a
prettier panel.

Try a watchpoint on a PIA port. You can leave the Memory panel open on
that address for as long as you like without adding a hit. When the count
changes, you know the guest touched the port. In [Chapter 24](ch24-the-mcp-server.md) you'll
use MCP to ask for the same evidence from outside the window.
