# Save States

Press a quick-save chord while a game is in motion, make a disastrous turn, and load the state again. The picture returns, the processor resumes between the same two instructions, and the next interrupt arrives on the same scanline. That last detail is the difficult one. A useful save state is not a bag of RAM plus the visible CPU registers. It is a continuation of every state machine that can affect what happens next.

CoCoVM stores that continuation in a `.ccstate` file. The file must be complete enough to resume in lockstep, yet it must not become a parcel containing copyrighted ROMs, multi-gigabyte media images, or host resources that make sense only in the process that created it. It must also survive being opened as untrusted input. By the end of this chapter, you will be able to account for both halves of that contract: what crosses the snapshot boundary, what is rebuilt around it, and why restore is a pipeline rather than a single deserialize call.

## A Machine, Minus Its Surroundings

The core follows the design decision in `DESIGN.md` section 9: the emulated machine is an owned tree of ordinary Rust structs. `Machine` owns the MC6809, the system bus, configuration, and scheduler state. The bus in turn owns the GIME or SAM-facing state, PIAs, cartridges, storage controllers, keyboard, cassette, printer, and DriveWire server. Because that tree avoids shared interior ownership such as `Rc<RefCell<_>>`, serde can walk it directly.

The tree is not the whole running application. A save state carries values that determine future emulation:

- CPU registers, pending interrupt state, RAM, device registers, and cartridge state;
- the scanline scheduler, audio-input history, and an in-flight WD1773 transfer buffer;
- machine configuration, including the variant and memory size;
- paths and SHA-256 digests identifying ROMs and mounted media.

It does not carry whole ROM, floppy, VHD, DriveWire, or tape images. Those remain files and are reopened at restore time. Nor does it carry host endpoints, filesystem handles, debugger watch tables, the rendered framebuffer, audio output waiting for the host, or reusable scratch buffers. Some are unsafe or meaningless in another process; others can be derived again.

That distinction is finer than “device state in, files out.” A sector transfer already in progress contains a small buffer of bytes fetched from a disk. The buffer travels because it is the controller's present state. The disk image from which those bytes came does not. Likewise, the emulated DMP-105 printer state can travel through a serializable enum, while a host print-file handle cannot.

The ROM boundary is explicit in `SystemBus`. RAM uses CBOR's native byte-string representation, while ROM deserializes as an empty box until the caller supplies the correct image. The bus variant is also skipped: it duplicates `MachineConfig::variant`, so accepting both would let a hostile file make address decoding disagree with the machine identity.

```rust,ignore
#[derive(Serialize, Deserialize)]
pub struct SystemBus {
    /// Which machine this bus decodes addresses for. ...
    #[serde(skip, default = "variant_placeholder")]
    pub variant: MachineVariant,
    /// CBOR-native bytes ... the single biggest snapshot payload, up to 2 MB.
    #[serde(with = "serde_bytes")]
    pub ram: Box<[u8]>,
    /// Skipped: COPYRIGHTED ROM bytes never travel through a snapshot;
    /// re-injected on restore through [`SystemBus::reattach_rom`].
    #[serde(skip)]
    pub rom: Box<[u8]>,
    pub gime: GIME,
    // ...
}
```
*Listing 22-1. RAM, ROM, and machine identity take three different serialization paths (crates/coco-core/src/bus.rs, lines 43–62, excerpted).*

This is why a `.ccstate` file is not a self-contained archival image. Moving it to another computer also requires the ROMs and media named by its references. The file is a checkpoint of a session, not a software-distribution format.

## The Container Before the Tree

A saved tree needs framing before a decoder can interpret it. CoCoVM's container begins with seven ASCII bytes, `CCSTATE`. Byte 7 is the container version. Bytes 8 through 11 hold a little-endian 32-bit schema version. Everything from byte 12 onward is a gzip stream whose uncompressed contents are CBOR.

![A ccstate file begins with magic, a one-byte container version, and a four-byte schema version, followed by gzip-compressed CBOR.](images/fig-22-01-container-layout.svg)
*Figure 22-1. A `.ccstate` file separates container framing from the serialized machine schema.*

![The snapshot carries the owned emulation tree and media references; restore reattaches files, host resources, and derived buffers around it.](images/fig-22-02-snapshot-boundary.svg)
*Figure 22-2. The snapshot carries the owned emulation tree and media references; restore reattaches files, host resources, and derived buffers around it.*

The two version numbers answer different questions. Container version 1 says how to locate and decode the body. Schema version 1 says what the decoded tree means. A future format could change compression or framing without pretending the machine fields changed; conversely, the machine schema could change while retaining the same envelope.

Saving builds a borrowing payload, encodes it as CBOR, compresses that byte vector, and prepends the header:

```rust,ignore
let payload = SnapshotPayloadRef { media, machine };
let mut cbor = Vec::new();
ciborium::into_writer(&payload, &mut cbor).map_err(|e| SnapshotError::Encode(e.to_string()))?;

let mut gz = GzEncoder::new(Vec::new(), Compression::default());
std::io::Write::write_all(&mut gz, &cbor).map_err(|e| SnapshotError::Encode(e.to_string()))?;
let compressed = gz
    .finish()
    .map_err(|e| SnapshotError::Encode(e.to_string()))?;

let mut out = Vec::with_capacity(HEADER_LEN + compressed.len());
out.extend_from_slice(CONTAINER_MAGIC);
out.push(CONTAINER_VERSION);
out.extend_from_slice(&SCHEMA_VERSION.to_le_bytes());
out.extend_from_slice(&compressed);
Ok(out)
```
*Listing 22-2. Saving wraps the serialized payload in gzip and an independently versioned header (crates/coco-core/src/snapshot/codec.rs, lines 46–61, excerpted).*

CBOR is binary, but serde's derived structs still encode maps with field names. That makes the payload less compact than a positional format and much easier to inspect and mutate in tests. Gzip removes much of the repeated-name cost and compresses long regions of similar RAM.

CoCoVM is still before version 1.0, so it promises no backward compatibility for snapshots. `load` accepts only the current container version and the current schema version. It rejects the schema before attempting decompression, which gives an old build a cheap, precise answer for a future file. There is no migration ladder that might partially reinterpret device state. An unreadable checkpoint is inconvenient; silently restoring a structurally different machine is worse.

> **Warning:** A save state is tied to the CoCoVM schema that wrote it. Keep durable software and data in ordinary ROM and media files, not only inside a `.ccstate` checkpoint.

The desktop save path adds one more filesystem defense. It flushes dirty media first, hashes the files as they now exist, writes the state to a `.ccstate.tmp` sibling, and renames that file over the destination. A failed flush prevents the snapshot from recording a digest for stale on-disk data, while the temporary file prevents an interrupted write from replacing a complete state with a truncated one.

## Teaching Serde What Not to Remember

Most fields need no special code beyond `Serialize` and `Deserialize`. The interesting fields are the exceptions. CoCoVM uses four recurring patterns.

First, `#[serde(skip)]` marks host-only or derived state. Deserialization supplies the field's default value. `Machine::after_restore` then rebuilds the canonical 640×240 RGBA framebuffer, restores its dimensions, reasserts the bus variant from the configuration, and delegates further repair into the bus and cartridge tree. Scratch graphics and audio vectors can remain empty because they grow when used.

Second, identity is derived rather than trusted. `snapshot::restore` sets `machine.bus.variant` from `machine.config.variant` before validation or media work. `Machine::after_restore` repeats the assignment for callers that deserialize a `Machine` by another route. A test even inserts a legacy, contradictory `bus.variant` key into CBOR and verifies that configuration wins in both directions.

Third, fixed byte arrays larger than serde's built-in 32-element array support use `serde_util::byte_array`. The helper serializes `[u8; N]` as native bytes, then converts the decoded vector back into exactly `[u8; N]`. A payload with the wrong length is rejected; it is never truncated or padded. This handles structures such as the Sound/Speech Cartridge's 2 KB (2,048-byte) RAM, declared in `crates/coco-core/src/ssc/board.rs`, without turning their size into an unchecked convention.

Fourth, saving and loading use twin payload types:

```rust,ignore
/// Everything a snapshot needs besides resolved media bytes: the machine
/// tree (config travels inside `machine.config`) plus where its media came
/// from.
#[derive(Serialize, Deserialize)]
pub struct SnapshotPayload {
    pub media: MediaRefs,
    pub machine: Machine,
}

/// Borrowing twin of [`SnapshotPayload`] with identical field names/layout,
/// so [`super::save`] can CBOR-encode by reference instead of cloning the whole
/// machine tree to pass it to `ciborium::into_writer`.
#[derive(Serialize)]
pub(super) struct SnapshotPayloadRef<'a> {
    pub(super) media: &'a MediaRefs,
    pub(super) machine: &'a Machine,
}
```
*Listing 22-3. The owned decode type has a borrowing serialization twin (crates/coco-core/src/snapshot/payload.rs, lines 14–30).*

The field names and layout match, so the wire representation is the same. The borrowing twin avoids cloning as much as 2 MB of RAM and the rest of the device tree merely to hand ownership to the encoder. This small type is preferable to adding clone pressure throughout the core.

Trait objects need a related technique. The bit-banger printer owns a `Box<dyn PrinterSink>`, which cannot meaningfully serialize a host file handle. A custom serde module maps supported sinks to a small enum. DMP-105 paper and mechanism state survive; file capture returns stopped. The restored machine reports that degradation as a typed note for the frontend rather than disguising it as a complete restoration.

## Media Travel by Reference

Every external image is represented by a path and a lowercase SHA-256 digest. `MediaRefs` has a system ROM, cartridge ROM entries identified by Multi-Pak slot and role, indexed floppy/VHD/DriveWire vectors, and an optional tape. The corresponding `MediaSources` type is deliberately not serializable. It holds the bytes or open images that the frontend resolved from those references.

Hashing a large image must not make a second image-sized allocation. `sha256_file` reads 8 KiB chunks, updates a `Sha256` accumulator, and discards each chunk. That matters for VHDs hundreds of megabytes long; the snapshot's memory cost stays tied to the machine tree rather than the largest attached disk.

At load time, `MediaRef::verify` produces one of three outcomes:

- `Ok` means the file exists and its digest matches.
- `Mismatch` means the path resolves but the bytes changed.
- `Missing` covers absence and other read failures.

The frontend treats a mismatch as a warning, reads or opens the file anyway, and appends the warning to the success toast. Missing media stays absent so the core restore pass can collect every required source and return one `MissingMedia` error naming them together. VHD and ordinary DriveWire images are reopened read-write; a DriveWire disk originally mounted from a read-only share is reopened read-only.

This policy recognizes two different failures. A changed disk may be exactly what the user expects after copying a state between machines, so CoCoVM permits an explicit degraded continuation. A missing disk gives the controller nothing to attach and cannot continue. A source with the wrong physical shape—an incompatible floppy geometry or oversized ROM—is a third case, `MediaShape`, because retrying the same file cannot help.

The save side flushes before hashing because disk and tape state may still be dirty in memory. The system ROM is a special case: CoCoVM hashes the live ROM bytes rather than rereading the path. If somebody replaces the ROM file during a session, restore warns that the current file is not the image the machine actually executed.

Media references also keep copyrighted bytes out of a state file, but that rule does not make the hash a security signature. SHA-256 here answers “is this the same content?” The path still comes from untrusted input, and the frontend chooses whether and how to open it.

## Restore Is an Ordered Construction

Serde decoding creates a tree, not a safe running machine. CoCoVM turns that tree into a VM through ordered steps, shown in Figure 22-3.

![Restore derives identity, validates shape, resolves and reattaches media, validates dependent transfers, rebuilds skipped state, and finally rebinds frontend resources.](images/fig-22-03-restore-pipeline.svg)
*Figure 22-3. Restore validates independent structure before attaching media, then validates state whose bounds depend on that media.*

The core sequence is compact enough to read as a checklist:

```rust,ignore
let SnapshotPayload { media, mut machine } = payload;
rederive_bus_identity(&mut machine);
validate_payload_shape(&machine)?;

let MediaSources {
    system_rom,
    cart_roms,
    disks,
    vhds,
    drivewire,
    tape,
} = sources;

let mut missing = Vec::new();
restore_system_rom(&mut machine, &media, system_rom, &mut missing);
restore_cart_roms(&mut machine, &media, cart_roms, &mut missing)?;
restore_disks(&mut machine, &media, disks, &mut missing)?;
restore_vhds(&mut machine, &media, vhds, &mut missing)?;
restore_drivewire(&mut machine, &media, drivewire, &mut missing)?;
restore_tape(&mut machine, &media, tape, &mut missing)?;

if !missing.is_empty() {
    return Err(SnapshotError::MissingMedia {
        descriptions: missing,
    });
}

// Must run after restore_disks: JvcDisk::data is skipped until
// reattached, else this false-flags every transfer.
validate_restored_disk_transfers(&mut machine)?;

machine.after_restore();
let notes = standing_notes(&mut machine);
Ok(RestoredMachine { machine, notes })
```
*Listing 22-4. The core restores identity, shape, media, dependent invariants, and derived state in that order (crates/coco-core/src/snapshot/restore.rs, lines 24–57, excerpted).*

Identity comes first so no later check observes serde's placeholder CoCo 3 variant. Shape validation then checks the machine configuration, exact RAM length for the selected memory size, cartridge topology, and scheduler bounds. A Multi-Pak nested inside another Multi-Pak is not real hardware. A CoCo Max input module cannot occupy a CoCo 3 address window owned by the GIME. Device-specific validators reject impossible indices, cursor positions, timing phases, and caps.

Media comes next. The system ROM is always required. Cartridge ROMs are matched by their slot and role; the Sound/Speech Cartridge needs both its SP0256-AL2 image and TMS7040 firmware. Floppy occupancy lives in the decoded controller tree, whereas VHD and DriveWire occupancy comes from media references because their image handles were skipped entirely. Restore rejects reference vectors longer than the hardware's drive count rather than ignoring unreachable entries.

An in-flight floppy transfer cannot be fully validated until its disk bytes have been reattached. Only then can the code prove that the recorded buffer position and target sector fit the restored image. This is why validation appears on both sides of media attachment rather than in one ceremonial call at the beginning.

Finally, `after_restore` allocates skipped buffers and repairs nested devices. The core emits typed notes for incomplete host-facing conditions: print capture stopped, the Deluxe RS-232 connection restored as loopback, or a Disto RTC left at placeholder time. The egui frontend immediately reinjects host time, the DriveWire clock, shares, print output, and the configured RS-232 endpoint. It releases all keyboard keys so a key held at save time cannot remain stuck, rebuilds path mirrors, resets frontend audio and pacing, and drops type-ahead queued outside the core. Once it supplies real host time, it removes the RTC placeholder note before presenting the remaining warnings.

The result respects ownership on both sides of the boundary. The core knows how to validate and repair emulated devices without opening arbitrary paths. The frontend owns filesystem policy, native handles, UI preferences, and messages.

## Treating a State File as Hostile

A `.ccstate` file can be stale, hand-edited, corrupt, or deliberately malicious. Header checks reject short input, wrong magic, unsupported versions, malformed gzip, and malformed CBOR as typed errors. They are only the outer defenses.

Gzip deserves a separate limit because its trailer is attacker-controlled and a small input can expand into a huge allocation. CoCoVM reads at most 64 MiB of decompressed CBOR. If the output reaches that exact cap, it performs a one-byte probe on the underlying decoder. End of stream means an exactly 64 MiB payload is allowed; another byte proves the limit was not merely reached but exceeded.

```rust,ignore
fn gunzip(bytes: &[u8]) -> Result<Vec<u8>, SnapshotError> {
    let mut out = Vec::new();
    let mut limited = GzDecoder::new(bytes).take(MAX_PAYLOAD_BYTES);
    limited
        .read_to_end(&mut out)
        .map_err(|e| SnapshotError::Decode(e.to_string()))?;
    if out.len() as u64 == MAX_PAYLOAD_BYTES {
        let mut probe = [0u8; 1];
        let more = limited
            .into_inner()
            .read(&mut probe)
            .map_err(|e| SnapshotError::Decode(e.to_string()))?;
        if more > 0 {
            return Err(SnapshotError::InvalidPayload(
                "payload exceeds MAX_PAYLOAD_BYTES".to_string(),
            ));
        }
    }
    Ok(out)
}
```
*Listing 22-5. Bounded inflation and a one-byte probe distinguish an exact-size payload from a decompression bomb (crates/coco-core/src/snapshot/codec.rs, lines 99–118).*

Save has defensive refusals too. A `Cart::Custom` is a test double with no serializable hardware shape, so saving returns `CustomCartNotSnapshotable`. DriveWire host work must be idle; otherwise a snapshot could capture guest-visible protocol state while dropping the pending host operation that completes it. The frontend performs the busy check before flushing and the core repeats it at the serialization boundary.

The deepest defenses are invariant checks backed by mutation tests. Tests save a valid machine, decompress its CBOR, replace named leaves, rebuild the container, and ask restore to handle the result. They put the scheduler past the field, make cycles spent meet or exceed the line budget, move a cassette bit index beyond a byte, place a WD1773 transfer index beyond its buffer, violate Sound/Speech timing state, and build an impossible nested Multi-Pak. Each assertion expects a specific error class or diagnostic rather than a panic. Another test inflates 70 MiB of zeroes through a real gzip stream and verifies the 64 MiB guard.

Those tests complement the positive acceptance gate. After booting a real ROM and warming into BASIC, the snapshot engine restores a fresh machine and runs the original and restored VMs side by side for 1,000,000 instructions. It compares step events, CPU state, scanline position, and finally RAM. Because it uses the full `Machine::step_instruction` path rather than the CPU-only shortcut, omitted GIME timing, PIA interrupts, cartridge ticks, audio events, or mid-line scheduler state soon diverge.

No test proves every future device field is present. The lockstep test instead gives omissions observable consequences, while the hostile-payload suite forces values that ordinary APIs cannot create. Together they test continuation and containment: a valid file keeps running identically, and an invalid one stops at an error boundary.

## From Engine to Toolbar

The same container supports three user-facing workflows, but they do not all use the word *snapshot* in the same sense.

Suspend is the durable lifecycle checkpoint described in [Chapter 21](ch21-the-virtual-machine-manager.md). The manager first writes a thumbnail of the current presented frame, then creates the machine's artifact directory and saves `suspended.ccstate`. Only after that succeeds does it suspend the DriveWire host, pause the live VM, mark the entry Suspended, and fold runtime into the definition. A failed state write leaves the machine Running. On a cold resume, the manager launches a fresh VM and restores the checkpoint; it deletes the file only after restore succeeds.

Quick states use five fixed files, `slot-1.ccstate` through `slot-5.ccstate`, shared across VM windows. The State selector probes file metadata each frame, so a save made in another window appears without a cache. Selecting a row only chooses a target. **Save** replaces that slot; **Load** replaces the current machine state. By default, the platform command modifier plus 1 through 5 loads, and command+Shift plus the same digit saves. The bindings are configurable and consumed before host input reaches the CoCo keyboard, as [Chapter 20](ch20-the-frontend.md) explains.

`TODO(screenshot): Capture a running VM window with the State selector open, showing all five slots with a mix of Empty and saved timestamps, the “Shared across VM windows” note, and the Save to File… and Load from File… entries.`

*Figure 22-4. The State selector with quick slots and file actions.*

A quick state saved on another CoCo variant does not silently transform the window. CoCoVM decodes it first, then asks whether to load a CoCo 1, CoCo 2, or CoCo 3 state into the current variant. **Load Anyway** replaces the machine while leaving its saved manager settings unchanged; **Cancel**, Escape, clicking outside, or suspending drops the pending load. Successful saves and loads produce short toasts. Hash mismatches and degraded restore notes are appended to the load toast, while hard failures use the error dialog.

Save and load controls are disabled while a machine is Suspended because changing the live VM would make it disagree with its frozen lifecycle checkpoint. A debugger pause is different and does not disable them. Named **Save to File…** and **Load from File…** actions use the same engine without changing which quick slot the toolbar targets.

Templates are adjacent but separate. **Save as Template** operates only on a Powered Off machine. Its code calls the copied `MachineDef` a snapshot, but it writes TOML configuration and copies owned media; it does not write a `.ccstate` or preserve CPU and device state. It resets statistics and omits suspended checkpoints, thumbnails, and print jobs. A Running or Suspended machine is refused because its attached media may still differ from the host files. The distinction from Chapter 21 now has a mechanical explanation: a save state continues one session, while a template starts another machine.

## Continuing at the Same Instant

A convincing restore is built from exclusions as much as inclusions. CoCoVM serializes the owned emulation tree, carries media identity instead of media content, and leaves host resources and derived buffers to explicit repair. The header lets it refuse an unknown format before doing expensive work. The restore pipeline establishes identity and invariants before the machine can execute. Mutation tests then make sure a corrupt continuation becomes an error rather than a new route to a panic.

That machinery is why a toolbar chord can appear instantaneous. Beneath it, a running tree becomes a versioned, bounded document and then becomes a running tree again, surrounded by newly opened files and newly bound host services. The next instruction sees the same machine, even though the process around it has been reconstructed.

Once a machine can be stopped and resumed at an exact instruction boundary, it becomes possible to inspect that boundary deliberately. Chapter 23, *The Debugger*, uses the same separation between core state and frontend tools to pause execution, disassemble memory, set breakpoints, and explain what the machine is doing before it takes the next step.
