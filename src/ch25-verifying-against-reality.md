# Verifying Against Reality

A green `cargo test` run can prove that an emulator does exactly what its tests
expect. It cannot prove that a Color Computer does the same thing. A mistaken
timer period copied into both the implementation and its test produces two
perfectly agreeing mistakes. A booting ROM is stronger evidence, but even that
can leave whole devices untouched and tolerate errors until a particular game
or cartridge reaches them.

The difficult part of emulation is therefore not writing assertions. It is
building a chain of evidence whose links fail in different ways. CoCoVM uses
focused tests to state local contracts, real ROMs to exercise the assembled
machine, hostile payloads to challenge assumptions, and instruction traces to
compare long executions with another emulator. Measurements and documented
hardware tests settle disputes that prose cannot.

This chapter turns that practice into a method you can reuse. By the end, you
will be able to choose the right authority for a hardware claim, decide at
which layer a regression belongs, and record the behaviors that the available
evidence still cannot settle.

## Evidence Has a Provenance

Hardware documentation is indispensable, but it is not one infallible book.
A service manual describes the machine as the manufacturer intended it to be
serviced. A chip datasheet describes a component, sometimes without the board
around it. A ROM disassembly shows what shipped software assumes. A reference
emulator embodies years of fixes, along with its own approximations. Community
references preserve experiments and details omitted elsewhere. The physical
machine decides what the physical machine does.

That gives us a working order when sources disagree:

1. A repeatable measurement or targeted test on hardware wins for the tested
   model and conditions.
2. Service manuals and chip datasheets define the intended circuit and give
   names to its signals, registers, and timing.
3. Shipping ROM bytes and disassembled ROM routines reveal the assumptions
   real software makes.
4. Reference emulators provide executable interpretations and long comparison
   runs, especially where they cite measurements.
5. Community references supply leads and useful experiments, but a disputed
   number needs independent confirmation.

This is not a score table in which a source at a higher row is always right.
A measurement of one CoCo 3 does not establish the behavior of every MC6847
revision. A ROM routine may compensate for a hardware quirk rather than
describe it. MAME may intentionally approximate an analog effect. The useful
question is narrower: *what exactly was observed, under what configuration,
and can another person reproduce it?*

![A verification pyramid with local tests at the base and physical measurements at the top.](images/fig-25-01-verification-pyramid.svg)
*Figure 25-1. Confidence rises when broad automated checks are challenged by increasingly independent evidence.*

Figure 25-1 is a pyramid of cost, not a claim that the top replaces the base.
Unit tests run on every change and identify a broken contract within seconds.
Boot tests cover more of the assembled machine but need copyrighted assets
that cannot live in the repository. Trace comparisons take preparation and
interpretation. A hardware experiment may need a particular board revision,
test program, and instrument. Each narrower layer checks assumptions shared by
the broader layer beneath it.

CoCoVM's hardware-verification instructions make the provenance rule explicit:
never guess. A claim is verified with a source, contradicted with both versions
named, or left unverifiable with the search described. The source tree carries
that provenance forward in comments. A number such as the GIME fast timer's
279.365 ns period is useful because the adjacent comment says that it was
checked against MAME and that a competing 70 ns claim is wrong. Without that
trail, the constant would be merely precise-looking.

## Tests Live Beside Their Contracts

Rust permits a module's tests to sit inside the production file. CoCoVM keeps
them in a sibling file instead: `pia.rs` has `pia_test.rs`, `rtc.rs` has
`rtc_test.rs`, and `drivewire/share/path.rs` has `path_test.rs`. The production
module includes its sibling only in test builds with `#[cfg(test)]` and a
`#[path = "..._test.rs"]` declaration.

The arrangement preserves private access without turning a large production
file into alternating blocks of implementation and fixtures. It also makes
the boundary visible in a directory listing. A change to `rtc.rs` invites a
look at `rtc_test.rs`; a new parser branch invites a case in the parser's
sibling rather than in a distant catch-all suite.

Tests under a crate's `tests/` directory play a different role. Cargo compiles
each as a consumer of the crate's public API. The `coco-core` integration suite
boots machines, maps buses, attaches cartridges, renders fields, and runs real
ROM routines. That separation is useful evidence in itself. A private helper
test can prove the helper's arithmetic; an integration test proves that the
same behavior remains reachable through the machine boundary.

A focused test should assert every observable part of its contract. An MC6809
instruction test checks the result, flags, register writeback, and cycles. A
DriveWire path test checks the exact error variant for an absolute host path,
a parent traversal, or a symlink escape. An assertion that merely says “an
error occurred” hides which guard actually fired.

The name should be equally exact. `hardwired_window_writes_are_dropped_not_shadowed_to_ram`
states an observable distinction. If the implementation accidentally writes
RAM beneath the ROM and the test checks only the immediate ROM read, the name
has exposed a missing assertion. Precise names and precise failures turn the
suite into an executable map of the model rather than a pile of examples.

There is still a circularity to manage. A unit test often shares the author's
reading of the same manual as the code. Synthetic ROMs are excellent for
isolating a bus or interrupt path, but the test author chose every byte. That
is why the suite climbs outward from helpers to public APIs, real ROMs, other
implementations, and hardware observations.

## Boot Until Something Observable Happens

A boot test begins with a user-visible claim. The stock CoCo 3 ROM eventually
prints its sign-on banner and an `OK` prompt. `crates/coco-core/tests/alive.rs`
turns that screen into an assertion without rendering a desktop window. It
reads the 32 by 16 text page at `$0400`, masks the inverse-video bit, and maps
VDG display codes to ASCII.

```rust,ignore
/// Read one row of the text screen as a decoded ASCII string.
fn screen_row(m: &mut Machine, row: u16) -> String {
    (0..COLS)
        .map(|c| vdg_to_ascii(m.bus.read(TEXT_BASE + row * COLS + c)))
        .collect()
}

#[test]
fn rom_paints_signon_banner_and_prompt() {
    // Enough fields for the cold-start to size RAM and print the banner.
    const MAX_FIELDS: usize = 400;
    let mut m = boot_machine();

    // The `OK` prompt is the last thing the cold-start prints, so wait for it
    // rather than the banner (which appears a few fields earlier).
    let ok_prompt =
        |m: &mut Machine| (0..ROWS).any(|r| screen_row(m, r).trim_start().starts_with("OK"));

    let mut alive = false;
    for _ in 0..MAX_FIELDS {
        m.run_field();
        if ok_prompt(&mut m) {
            alive = true;
            break;
        }
    }

    assert!(
        alive,
        "OK prompt never appeared; row0 = {:?}",
        screen_row(&mut m, 0)
    );
    assert!(screen_row(&mut m, 0).contains("EXTENDED COLOR BASIC"));
    assert!(screen_row(&mut m, 1).contains("TANDY"));
    assert!(screen_row(&mut m, 2).contains("MICROSOFT"));
}
```
*Listing 25-1. A boot test waits in emulated fields and decodes the text page directly (crates/coco-core/tests/alive.rs, lines 31–66, excerpted).*

The stopping condition matters. A fixed 400-field run followed by an assertion
would work, but it would spend unnecessary time after a fast boot. Waiting for
the last expected milestone also produces a better failure boundary: either
the ROM reached `OK` within the budget or it did not. The banner assertions
then prove that the prompt was not an accidental pair of characters elsewhere
on the screen.

![A loop that boots a machine, runs one field, decodes the text screen, and either succeeds at OK or continues until its field budget expires.](images/fig-25-02-boot-loop.svg)
*Figure 25-2. A boot test advances emulated time until an observable condition or a deterministic budget ends the run.*

This loop crosses much more machinery than its small assertion suggests: reset
vectors, MC6809 execution, memory mapping, PIA field-sync interrupts, scanline
scheduling, and the ROM's text output. It does not identify which part failed.
That is the bargain of an end-to-end test. When it goes red, focused tests and
traces provide the localization.

The ROM itself cannot be committed with CoCoVM. `coco3.rom` must be installed
in the asset directory, and the CoCo 3 boot smoke tests require it. Other
integration tests depend on disk images and firmware from a separate test
bundle. The `test-assets` crate fetches that bundle on demand, once per process,
under a process-shared file lock. If fetching fails, it warns and lets callers
skip tests that have always treated those images as optional.

```rust,ignore
/// Fetch the bundle if `path` is absent — at most once per process, so a
/// failure costs one attempt, not one per test. Never panics: on failure it
/// warns on stderr and leaves the callers to skip as they always have.
pub(crate) fn ensure_present(path: &Path) {
    if path.exists() {
        return;
    }
    static FETCHED: OnceLock<()> = OnceLock::new();
    FETCHED.get_or_init(|| {
        if let Err(e) = fetch_bundle_locked(path) {
            eprintln!("test-assets: could not fetch the test bundle ({e}); disk tests will skip");
        }
    });
}
```
*Listing 25-2. Optional test assets fail softly without turning every test into another download attempt (crates/test-assets/src/fetch.rs, lines 28–41).*

Skipping is appropriate only when the asset is explicitly optional. A test
must not turn a product failure into a skip. The distinction is visible in the
suite: the baseline CoCo 3 boot expects its system ROM, while individual disk,
speech, or firmware tests print a specific skip message when their separate
asset is absent. An offline run remains useful, and a fully provisioned run
adds the evidence that only real software can provide.

## A GUI Is Still a State Machine

Desktop code does not require a desktop to be tested. `coco-egui` uses
`egui_kittest` to construct the manager or a VM window, lay it out into an
AccessKit tree, find controls by accessible label, send input, and inspect the
following frames. The test sees the same immediate-mode UI state transition as
the application without opening a native window.

Immediate mode makes time visible. A click is not one function call. The
pointer first hovers the widget for a frame; the press and release occupy the
next interaction; egui reports `clicked` on release. A newly opened window may
spend one invisible frame measuring itself before it appears in the accessibility
tree. The shared harness encodes both rules so individual tests do not rely on
fragile sequences of `step()` calls.

```rust,ignore
/// Two frames, for a window or modal opened outside a click: egui lays a new
/// one out in an invisible sizing pass first, absent from the AccessKit tree.
pub(super) fn show_new_window<S: 'static>(harness: &mut egui_kittest::Harness<'static, S>) {
    harness.step();
    harness.step();
}

/// Click the widget labelled exactly `label`: hover one frame, then press and
/// release across the next two — egui fires `clicked` on the release.
pub(super) fn click<S: 'static>(harness: &mut egui_kittest::Harness<'static, S>, label: &str) {
    harness.get_by_label(label).hover();
    harness.step();
    harness.get_by_label(label).click();
    harness.step();
    harness.step();
}
```
*Listing 25-3. The UI harness gives hover, click, and window creation their real frame boundaries (crates/coco-egui/src/ui_tests/harness.rs, lines 91–106).*

This is more than test ceremony. Queries by accessible label exercise the
interface exposed to assistive technology. A dialog test can type into a field,
cancel, and prove that persistent state did not change. A manager test can open
a menu, create a machine, and inspect the resulting entry. The test remains
headless because its claim is about state and accessibility, not GPU pixels.

Pixel-perfect presentation is a different claim. A harness can inspect shapes,
colors, and layout bounds, but it cannot establish that a native viewport looks
right on every platform. Those checks remain targeted manual captures where a
chapter needs them. The method is to automate semantics and reserve a display
for the visual property that only a display can show.

## Treat Stored and Host Data as Hostile

Emulators consume unusually powerful inputs. A save state can reconstruct deep
device state. A DriveWire guest can name host files. A downloaded archive can
become a boot disk. Tests should ask what happens when those inputs violate an
invariant that ordinary APIs always preserve.

Snapshot tests begin with a valid `.ccstate`, decompress its CBOR payload,
change one named field, rebuild the container, and restore it. That method
reaches states no public setter can create: a cassette bit index above seven,
a WD1773 transfer index beyond its buffer, a TMS7000 timer phase beyond its
period, or a scanline beyond the field. The expected result is a typed restore
error, not a panic and not a delayed failure after the machine starts running.

```rust,ignore
fn mutate_cbor(cbor: &[u8], path: &[&str], new_value: Value) -> Vec<u8> {
    let mut root: Value = ciborium::from_reader(cbor).expect("decode cbor");
    *navigate(&mut root, path) = new_value;
    let mut out = Vec::new();
    ciborium::into_writer(&root, &mut out).expect("encode cbor");
    out
}

// ...

fn navigate<'a>(root: &'a mut Value, path: &[&str]) -> &'a mut Value {
    let mut cursor = root;
    for key in path {
        let map = cursor
            .as_map_mut()
            .unwrap_or_else(|| panic!("expected a map navigating to {key:?}"));
        cursor = &mut map
            .iter_mut()
            .find(|(k, _)| k.as_text() == Some(*key))
            .unwrap_or_else(|| panic!("missing CBOR map key {key:?} (path {path:?})"))
            .1;
    }
    cursor
}
```
*Listing 25-4. Hostile snapshot tests mutate a valid serialized tree at a named field (crates/coco-core/tests/snapshot_engine/hostile_payload.rs, lines 50–72).*

The mutation helper is allowed to panic because a missing key means the test
fixture no longer describes the schema it claims to test. The production
restore path receives the hostile value and must reject it deliberately. This
separation avoids mocking the decoder or adding a public escape hatch solely
for tests.

DriveWire shares face a different boundary: guest syntax must never become an
unchecked host path. Tests try `/etc/passwd`, Windows drive syntax, NULs,
backslashes, excess length, `..` above the guest root, symlinks that escape a
share, dangling links, and roots replaced after configuration. Resolution
canonicalizes the host object and checks that it remains inside the configured
root. Exact errors distinguish an unknown share from an invalid guest path, a
missing object, and an escape attempt.

Downloads use a commit protocol. The NitrOS-9 EOU installer writes only the two
expected archive entries, gives them `.part` names, hashes the entire stream,
and renames them only after the SHA-256 matches the pinned digest. A truncated
or changed archive installs nothing and removes partial files. Tests provide
synthetic zip streams, wrong digests, missing entries, and early EOF without
touching the network. As with a snapshot, the dangerous input is real; only
the transport is replaced.

The common rule is to validate at re-entry. Live device methods preserve their
own invariants, but deserialization bypasses the history that established them.
A guest path crosses from emulated software to the host filesystem. A download
crosses from an untrusted stream to a durable filename. Each boundary checks
the complete shape before the data earns ordinary trust.

## When Two Machines Disagree

Focused tests answer a question you already knew to ask. A trace diff finds the
first question you did not know to ask. CoCoVM can log the MC6809 state before
each instruction: PC, A, B, X, Y, U, S, DP, and CC. MAME can log the same
fields. `tools/tracediff.py` parses both formats, aligns a small leading offset,
and walks them together until a register or PC differs.

The first divergence matters more than the thousand that follow. One wrong
carry flag changes a branch, which changes the PC, which changes every later
state. The tool groups register disagreements by the instruction that produced
them and stops treating the cascade as a thousand independent bugs. Interrupts
need controlled comparison windows because two otherwise matching machines
can enter an asynchronous handler at slightly different points.

This extends the method from [Chapter 6](ch06-trusting-the-cpu.md). There, the
trace challenges the MC6809 core. At the whole-machine level, it also challenges
memory maps, device registers, cartridge signals, and interrupt plumbing. A
game that fades to black can run hundreds of thousands of matching instructions
before the first read from a wrongly mapped byte. The screen symptom is far
away; the trace points at the read.

The Sound/Speech Cartridge adds a second processor. Its TMS7040 firmware trace
uses a separate `scripts/ssc-trace-diff.py` that compares A, B, ST, SP, PC, and
disassembly with MAME. The script records an important limitation: MAME's
device timeslices can move a timer interrupt by one instruction, so the
comparison may resynchronize short shifts rather than call each one a model
failure. At the pinned commit, its recorded reference boot agrees for 32,308
instructions with two such resynchronizations, up to an injected host byte.

A reference trace is not an oracle. Two emulators can share a bad document, and
intentional scheduling approximations can differ. It is the final arbiter of
*where their observable executions part*, not automatic proof that one side is
correct. Once the first divergence is known, manuals, ROM code, measurements,
and smaller tests decide which model to change.

## Keep the Unknowns in the Model

An unverified behavior does not become verified because the emulator needs a
value. CoCoVM marks such choices next to the code with `KNOWN GAP` or
`UNVERIFIED`. The book follows the same rule: it describes the implemented
fallback, says what remains unknown, and does not promote a plausible constant
into a hardware fact.

![A table of CoCoVM's explicit known gaps: PAL field-sync edges, address-dependent SAM R0 speed, and full SAM M0:M1 decoding.](images/fig-25-03-known-gaps.svg)
*Figure 25-3. The pinned source keeps three unresolved hardware claims visible at their decision points.*

The register is small enough to be useful. PAL field-sync offsets are unclear
in the available MAME source, so both edges currently collapse to the last PAL
scanline. The SAM's R0 speed strobe is modeled as globally fast even though
real hardware makes ROM fast and RAM slow; the comment notes that MAME makes
the same simplification. Finally, the implementation uses M1 as a 64K versus
not-64K shorthand rather than modeling the full M0:M1 selection among 4K, 16K,
32K, and 64K configurations.

These comments perform three jobs. They stop a reader from mistaking the code
for a complete specification. They tell a future test author what experiment
would add new evidence. They also prevent nearby prose—including this book—from
quietly claiming more than the emulator knows. A known gap is not an apology;
it is a named edge of the current model.

## Four Plausible Models That Needed Better Evidence

The method becomes concrete in four cases from the source history. Each began
with a plausible model and ended when a different kind of evidence challenged
it.

### The Timer Was Four Times Too Fast

Two references gave incompatible periods for the GIME fast timer. One said
279.365 ns, approximately 3.58 MHz. Another said 70 ns, approximately 14.3 MHz.
The latter clock would tick about four times as fast, not five. CoCoVM's design
notes refused to choose on authority alone and called for comparison with a
reference emulator.

The implemented model follows MAME's GIME code: the timer receives four ticks
per normal-speed 894,886 Hz CPU cycle, or two per double-speed cycle, because
its 3.579545 MHz source is fixed to the video crystal. A step-fidelity test
proves that the normal machine pipeline advances the timer while the raw CPU
escape hatch does not. That test protects integration; the MAME comparison is
the independent evidence for the clock itself. Keeping those two claims apart
prevents a self-consistency test from being presented as measurement.

### Thirty-Two Vector Bytes Beat a Printed Alias

The top of the address space contains the MC6809 hardware vectors. SEB
Unravelled II described the CoCo 3's `$FFE0–$FFFF` range as an alias of the
`$BFE0–$BFFF` ROM bytes. MAME's CoCo 3 source instead cites William Astle's
real-hardware test: all 32 bytes are hardwired to the internal ROM, regardless
of the selected ROM bank, all-RAM mode, MMU state, or inserted cartridge.

CoCoVM follows the hardware result. Bus tests install marked internal and
cartridge ROMs, switch mapping modes, and check every address in the window.
They also prove that writes are dropped rather than hidden in RAM underneath.
The lesson is not that disassemblies are poor sources. It is that a targeted
hardware test can distinguish two mappings whose reset vectors often contain
the same useful bytes.

### The Cassette ROM Drew an Uneven Wave

The cassette's nominal 1,200 and 2,400 Hz labels are not enough to reproduce
the waveform that the ROM writes. The relevant Color BASIC routine lies
outside the available disassembly. CoCoVM therefore runs the stock ROM through
`CSAVE`, captures every cassette DAC transition with a cycle timestamp, and
measures the modal midpoint-crossing intervals.

The result is asymmetric. A zero bit uses high and low halves of 396 and 418
CPU cycles; a one bit uses 207 and 227. Playback mirrors those widths because
the ROM demodulator classifies polling-loop counts near a boundary where a
perfectly symmetric nominal waveform can fail. Unit tests then synthesize and
demodulate bytes using the measured constants, while ROM boot tests perform
`CSAVE` and `CLOAD` round trips. Measurement supplies the numbers; automation
keeps them wired into the system.

### HALT Released One Instruction Too Early

An FD-502 read can hold HALT* while the WD1773 prepares the next byte, then
signal completion with NMI. CoCoVM once acknowledged the pending NMI as soon as
HALT* released. On an MC6809, interrupt recognition occurs at an instruction
boundary: the released `STB ,X+` must execute before the completion NMI. Taking
NMI first dropped the last byte of each 256-byte sector, leaving `$00` in
memory.

The fix records whether the previous machine unit was halted and allows one
instruction before polling cartridge interrupts. Its regression test boots
Disk BASIC, synthesizes a machine-language file filled with a nonzero marker,
loads 600 bytes across three sectors, and compares every destination byte.
The assertion targets the user-visible failure while the test's comment keeps
the bus-level cause attached to it. If the ROM assets are absent, the test says
which assets are missing and skips; when they are present, the real DSKCON path
decides the result.

## A Verdict with Boundaries

Verification is not a ceremony performed after the emulator is written. It is
how the model is written. Local tests state contracts. Boot tests ask real
software to use the assembled machine. Headless UI tests advance the same
frame state as a native window. Hostile inputs challenge invariants at trust
boundaries. Trace diffs locate the first disagreement. Hardware measurements
settle the cases that documents and other implementations leave ambiguous.

The green test run now means something more precise than “the code works.” It
means the checked contracts still hold, the available assets still boot, and
the recorded edge cases still fail safely. The known-gaps register states what
that verdict excludes. That boundary is part of the result.

Chapter 26, *Performance*, applies the same discipline to speed. A fast emulator
is not one that felt responsive during development; it is one measured under
named workloads, with output checked so an optimization cannot win by doing
less work.
