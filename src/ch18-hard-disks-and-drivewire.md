# Hard Disks and DriveWire

A floppy drive makes its work audible. You hear the motor, then the head stepping across tracks, while a directory arrives a sector at a time. A hard disk ought to make less fuss, but an original Color Computer has no hard-disk controller waiting behind an unused register. The two devices in this chapter are later agreements between software and an emulator.

The first agreement is a seven-byte *virtual hard disk*, or VHD, interface. NitrOS-9 writes a sector number and a memory address, asks for a transfer, and finds 256 bytes moved without a controller, cable, or interrupt. The second is DriveWire: a byte protocol that sends sector requests through two Becker-port registers to a server on the host. HDB-DOS gives Disk BASIC that service; NitrOS-9 uses it for disks, virtual serial lines, host files, and printing.

Suppose your program saves a file and then hangs. On the VHD path, a slow host write can hold up the emulated processor. With DriveWire, the CPU can keep running while the server waits for a worker thread. Following one sector through both paths gives you a way to tell where the wait occurs.

## Seven Registers and a Flat File

The VHD interface occupies `$FF80` through `$FF86`. It exposes two drives, selected by writing 0 or 1 to `$FF86`. Any other value deselects both. Each attached image is a flat sequence of 256-byte sectors: logical record number *n* begins at byte offset *n* × 256. There is no header, geometry table, track, or side.

| Address | Write | Read |
| --- | --- | --- |
| `$FF80` | Logical record number, bits 23–16 | `0`, or open bus if deselected |
| `$FF81` | Logical record number, bits 15–8 | `0`, or open bus if deselected |
| `$FF82` | Logical record number, bits 7–0 | `0`, or open bus if deselected |
| `$FF83` | Command | Last status, or open bus if deselected |
| `$FF84` | Buffer address, bits 15–8 | `0`, or open bus if deselected |
| `$FF85` | Buffer address, bits 7–0 | `0`, or open bus if deselected |
| `$FF86` | Drive select | Open bus |

The three commands are Read (`$00`), Write (`$01`), and Flush (`$02`). A status of `$00` means success, `$02` means no image is mounted, `$05` means host I/O failed, and `$FE` means the command byte is unknown. Insertion sets status to `$FF`, the power-on state. The address latches do not read back their values; software must remember what it wrote.

![The VHD register window latches a sector and logical buffer address, then moves one 256-byte sector through the bus and MMU.](images/fig-18-01-vhd-registers.svg)
*Figure 18-1. The VHD register window latches a sector and logical buffer address, then moves one 256-byte sector through the bus and MMU.*

A Read clears a 256-byte temporary buffer, fills as much as the image contains, and writes the whole buffer to guest memory. A short final sector is therefore padded with zeroes, and a read wholly beyond the file also returns zeroes. Write grows the image when necessary, including a zero-filled gap before a distant sector. Flush asks the host file to push buffered writes onward; doing nothing is enough for an in-memory test image.

Watch where the loop calls `self.write` in Listing 18-1.

```rust,ignore
/// READ: fetch the sector at `drive`'s LRN (zero-padding any short/EOF
/// tail) and transfer it to `drive`'s buffer address through the CPU's
/// logical address space (MMU-translated), like real CPU-driven code.
fn vhd_read_sector(&mut self, drive: usize) {
    let offset = vhd_sector_offset(self.vhd.drives[drive].lrn);
    let mut buf = [0u8; vhd::SECTOR_SIZE];
    let read_result = self.vhd_image_mut(drive).read_at(offset, &mut buf);
    match read_result {
        Ok(_) => {
            let buffer_addr = self.vhd.drives[drive].buffer_addr;
            for (i, byte) in buf.iter().enumerate() {
                self.write(buffer_addr.wrapping_add(i as u16), *byte);
            }
            self.vhd.drives[drive].status = vhd::status::OK;
        }
        Err(_) => self.vhd.drives[drive].status = vhd::status::IO_ERROR,
    }
}
```
*Listing 18-1. A VHD Read enters memory through the ordinary system bus (`crates/coco-core/src/bus/vhd_bridge.rs`, lines 47–64).*

The buffer is a 16-bit *logical* address. On a CoCo 3, every byte in this loop takes the GIME translation active at that address. Incrementing past `$FFFF` wraps to `$0000`, and a buffer that overlaps I/O performs I/O. That last case explains the device's reentrancy guard: a transfer that reaches `$FF83` must not recursively start another command and overwrite the outer command's result. Register writes encountered elsewhere in the window still take effect.

CoCoVM performs the command synchronously on the emulation thread because the MAME-compatible contract makes the completed transfer visible as soon as the command write returns. This is unlike the asynchronous DriveWire host path we will meet shortly. It is practical for an already-open image, but it also means a slow VHD host file can pause emulation during its read, write, or flush.

Two details remain implementation knowledge rather than hardware facts. The device starts with drive 0 selected; the code marks that default as inferred. It also maps a host flush failure to `$05`, a useful extension not verified against MAME. There was no physical VHD board whose power-on latch or flush error can settle either question.

## HDB-DOS: Disk BASIC Changes Its Transport

HDB-DOS is Disk BASIC with a hard-disk driver. From the BASIC prompt, familiar commands still do the work:

```basic
DIR
10 REM WRITTEN THROUGH DRIVEWIRE
SAVE "HELLO"
```
*Listing 18-2. Save a short BASIC program through HDB-DOS (example session).*

The program does not know whether sectors reach a virtual hard disk, a DriveWire server, or another HDB-DOS backend. CoCoVM does not implement HDB-DOS; it runs an HDB-DOS ROM whose driver talks to the emulated interface. That boundary matters when we assign evidence: a successful `SAVE` verifies the server and the guest ROM together, not a reimplementation of BASIC's filesystem in Rust.

DriveWire exposes four configured drives numbered 0 through 3. Ordinary DriveWire clients put a drive number and a 24-bit logical sector number, or LSN, in every request. HDB-DOS instead treats the address space as consecutive 35-track Disk BASIC images. Each image is 630 sectors: 35 × 18. In HDB-DOS mode, CoCoVM ignores the wire drive byte for configured media and calculates

```text
drive     = LSN / 630
local LSN = LSN % 630
```
*Listing 18-3. Split a logical sector number into a drive and a sector on that drive (pseudocode).*

Thus global sector 630 is local sector 0 on drive 1. NitrOS-9's native DriveWire driver already sends a real drive and local LSN, so this remapping must be disabled after HDB-DOS has bootstrapped such a system. Named objects are the exception: if the wire drive already identifies one, it bypasses the division.

## A Disk Transaction over Two Registers

The *Becker port* reduces the guest-facing transport to `$FF41` and `$FF42`. Reading status at `$FF41` returns bit 1 set when a reply byte is ready. Reading data at `$FF42` removes the next reply byte; writing it contributes one request byte. A write to status is swallowed. On a CoCo 3 these addresses lie in the `SCS*` window, so INIT0's MC2 bit must open that window. With DriveWire enabled, the Becker port gets the first chance to respond. That is why the Games Master Cartridge in [Chapter 14, *Sound Chips and Synthetic Speech*](ch14-sound-chips-and-synthetic-speech.md) loses its sound port at `$FF41`.

```rust,ignore
pub(super) fn becker_read(&mut self, addr: u16) -> Option<u8> {
    let dw = self.drivewire.as_mut()?;
    dw.poll_host();
    match addr {
        BECKER_STATUS => Some(dw.status_read()),
        BECKER_DATA => Some(dw.data_read()),
        _ => None,
    }
}

// ...

pub(super) fn becker_write(&mut self, addr: u16, val: u8) -> bool {
    if self.drivewire.is_none() {
        return false;
    }
    match addr {
        BECKER_STATUS => true, // writes swallowed while Becker is enabled
        BECKER_DATA => {
            let cycle = self.cycle_clock;
            self.drivewire.as_mut().unwrap().data_write(val, cycle);
            self.deliver_drivewire_print();
            true
        }
        _ => false,
    }
}
```
*Listing 18-4. The Becker intercept polls host work before reads and timestamps each request byte (`crates/coco-core/src/bus/io.rs`, lines 29–58).*

The port does not frame packets. The server's state machine gives each byte meaning according to the opcode and the bytes already received. A Read request begins with opcode `$52`, followed by a drive byte and a big-endian 24-bit LSN. On success, the reply is status `$00`, 256 data bytes, then a two-byte big-endian checksum. The checksum is the ordinary 16-bit sum of the sector's bytes. Its error constant is named CRC, but no polynomial is involved and the largest possible sum, 65,280, cannot overflow 16 bits.

![A DriveWire Read crosses the Becker data register as an opcode and four-byte request followed by status, sector data, and a checksum.](images/fig-18-02-drivewire-read.svg)
*Figure 18-2. A DriveWire Read crosses the Becker data register as an opcode and four-byte request followed by status, sector data, and a checksum.*

Read Extended (`$D2`) reverses who verifies the sum. The server sends 256 bytes first, even when the underlying read failed, then waits for the client's two-byte checksum and returns a status. Retry opcodes repeat both forms. A Write sends opcode `$57`, the four-byte header, 256 data bytes, and the checksum; the server rejects a mismatch before touching the image. The remaining disk errors distinguish checksum failure (`$F3`), read failure (`$F4`), write failure (`$F5`), and an absent or invalid drive (`$F6`).

An incomplete packet cannot reserve the parser forever. Every byte written to `$FF42` carries the current CPU-cycle count. If more than 447,443 cycles pass while the parser is not idle, the next byte abandons the old transaction and becomes a fresh opcode. That is 250 ms at the CoCo 3's maximum 1,789,772.5 Hz clock. The timeout measures emulated CPU progress, not host wall time, which keeps a replay deterministic. Each received byte starts the interval again.

Host-backed sector I/O adds another state. Once a complete request is available, the server submits the file operation to a worker and returns control to the VM. A client is required to wait for the reply. If it sends an early opcode instead, CoCoVM cancels the outstanding result and treats that new byte as a new request. Cancellation is cooperative; host work already inside a system call may still finish, so a submitted write is conservatively marked dirty before it leaves the emulation thread.

## Fifteen Serial Lines in One Byte Stream

DriveWire is also a serial-port multiplexer. NitrOS-9 maps 15 channels into device names: channel 0 is `/TERM`, channels 1 through 13 are `/N1` through `/N13`, and channel 14 is `/MIDI`. A poll operation tells the guest which channel has bytes waiting; separate operations fetch a block, write one byte or a block, open and close paths, and report line settings. CoCoVM consumes communication settings but does not model a physical UART.

Each channel has two 4,096-byte queues, one in each direction. That fixed capacity is essential because the protocol has no guest-output flow control. A host send returns a short count when the guest-bound queue fills. Guest bytes that arrive after the host-bound queue fills cannot be refused on the wire, so the server drops and counts them. Polling is round-robin, preventing a busy channel from hiding another indefinitely.

```rust,ignore
/// Virtual serial channels a poll reply can address. The reply's low nibble
/// carries `channel + 1`, so values 1–15 name channels 0–14 (specification,
/// "The SERREAD / POLL Transaction"; `dwio.asm` `mode00`). NitrOS-9 maps
/// `/TERM` to 0, `/N1`–`/N13` to 1–13, and `/MIDI` to 14.
pub const CHANNEL_COUNT: usize = 15;

/// Bytes each direction of one channel can hold. Host senders see a short
/// write when the guest-bound queue is full; guest writes past a full
/// host-bound queue are dropped and counted, because the wire has no flow
/// control for them.
pub const CHANNEL_BUFFER_BYTES: usize = 4096;
```
*Listing 18-5. Channel count and capacity follow from the poll encoding and lack of flow control (`crates/coco-core/src/drivewire/channel.rs`, lines 17–27).*

A host API cannot safely identify an open channel by number alone. The guest can close `/N1` and reopen it while a service still holds the old reference. CoCoVM therefore puts a session number and an epoch in each handle. Reopening changes the session; reset, restore, and stop change the epoch. Operations through an earlier handle fail as stale instead of injecting data into a different guest session.

Snapshot restore needs a gentler shutdown. Bytes the guest already wrote remain available for the host to drain. Bytes queued toward the guest are delivered, then the channel reports a hangup. Host services and their open handles do not pretend to survive serialization.

## Commands That Borrow a Channel

The NitrOS-9 `dw` utility types commands into a virtual serial channel. CoCoVM recognizes a deliberately bounded subset:

```sh
dw server dir /shared
dw server list /shared/readme.txt
dw disk show
dw disk show 0
dw disk insert 1 /shared/system.dsk
dw disk eject 1
dw disk eject all
```
*Listing 18-6. Inspect the server and change the disk in drive 1 (example shell commands).*

Verbs ignore case and accept an unambiguous abbreviation. A path is the remainder of the line, so spaces survive parsing. `server dir` lists a host share directory, while `server list` streams a file's bytes. `disk show` describes configured and guest-mounted images. Insert and eject affect only the current running session; they do not rewrite the saved machine definition.

Every reply starts with either `OK command successful` or `FAIL nnn text`, followed by LF then CR. Payload lines use CR LF. Failure text is cut so the complete status fits the guest utility's 256-byte buffer. Errors use DriveWire's result-code families, including 10 for syntax, 101 for an invalid drive, 102 for an empty drive, 203 for a missing insert file, and 205 when the host service cannot accept work.

Figure 18-3 follows a command across both halves of the design. The channel recognizes a complete line, the command task submits host operations, and completed bytes return through the channel. The emulation thread never opens the requested file itself.

![Fifteen virtual channels share the Becker stream, and a `dw` command crosses a bounded host worker before its reply returns.](images/fig-18-03-channels-command.svg)
*Figure 18-3. Fifteen virtual channels share the Becker stream, and a `dw` command crosses a bounded host worker before its reply returns.*

Output is streamed rather than accumulated without limit. The command advances only while no host request is pending. It first copies as much output as the channel accepts, waits if capacity remains full, then submits the next filesystem job. When no more jobs remain, it hangs up the command side of the channel.

```rust,ignore
/// Queues output, then submits the next job or hangs up.
fn advance(&mut self, index: usize) {
    let Slot::Active(active) = &mut self.commands.slots[index] else {
        return;
    };
    if active.request.is_some() {
        return;
    }
    if !active.output.is_empty() {
        let Ok(accepted) = self
            .channels
            .send(active.handle, active.output.make_contiguous())
        else {
            self.commands.slots[index] = Slot::Idle;
            return;
        };
        active.output.drain(..accepted);
        if !active.output.is_empty() {
            return;
        }
    }
    let Some(job) = active.task.next_job(&self.shares) else {
        let _ = self.channels.hangup(active.handle);
        self.commands.slots[index] = Slot::Passed(active.handle);
        return;
    };
    match self.host.submit(job) {
        Ok(id) => active.request = Some(id),
        Err(SubmitError::Full(_)) => self.commands.wake = true,
        Err(SubmitError::Stopped(_)) => {
            active.reply_fail(&Failure::new(
                code::SERVER_NOT_READY,
                "DriveWire host service is not running",
            ));
            self.commands.wake = true;
        }
    }
}
```
*Listing 18-7. A command alternates bounded channel output with bounded host work (`crates/coco-core/src/drivewire/command.rs`, lines 359–396).*

## Named Objects above the Disk Drives

DriveWire *named objects* let a guest open or create a host file by name, then address it with the ordinary sector opcodes. A request carries a mount-or-create opcode, a one-byte name length, and the name. The one-byte reply is either 0 for failure or the allocated drive number.

Configured images occupy drives 0 through 3. Named objects begin at drive 255 and count downward, eventually wrapping at 4. CoCoVM keeps at most eight objects mounted. When the ninth distinct file arrives, it replaces the least recently returned object, but allocation continues its downward walk rather than immediately reusing the victim's number. A guest still using that old drive therefore receives “not ready” instead of another file's sectors.

Each completed named-object request ends the previous lease, whether the new request succeeds or fails. A successful request leases the returned object. The mounted object can remain after its lease ends, ready for a later call. A partial final sector reads with zero padding because an object is a byte stream rather than a disk; a sector wholly beyond its end still fails.

Snapshots store the name, guest share path, drive number, and write-protection state, but never an open host handle. After restore, the frontend installs the current share table and CoCoVM opens each object again by name. It accepts the result only if the normalized guest path still matches. A missing file, failed open, or name that now resolves through a different share drops the object so the recorded drive cannot silently refer to something else.

## Shares Are a Security Boundary

A share gives guest software a named root on the host. At the top level, `/games` or `/work` selects a configured share; components below it select directories and files. Paths use printable ASCII. CoCoVM rejects high-bit characters, `/` inside a component, leading or trailing spaces, and the characters `\:*?"<>|`, giving the guest one portable filename alphabet across host operating systems.

Parsing happens in two stages. First, purely lexical normalization removes empty components and `.`, and makes `..` pop one component. At a share root, another `..` returns to the virtual top level; at the top it stays there. No lexical parent can name a host directory above the share.

Second, the host job canonicalizes both the share root and the requested target. The target must start with the canonical root as a path, not as a string prefix. An in-root symlink is allowed; an escaping or dangling symlink is rejected. Directory listings omit names the guest cannot express and symlinks that resolve outside the root.

![A guest path is normalized, resolved against a canonical share root, checked for containment, and only then opened under a lease.](images/fig-18-04-share-confinement.svg)
*Figure 18-4. A guest path is normalized, resolved against a canonical share root, checked for containment, and only then opened under a lease.*

```rust,ignore
pub(super) fn resolve_existing(
    guest: &GuestPath,
    table: &ShareTable,
) -> Result<Resolved, ShareError> {
    let (access, root) = share_root(guest, table)?;
    let candidate = guest
        .components
        .iter()
        .fold(root.clone(), |path, component| path.join(component));
    let host = fs::canonicalize(&candidate)?;
    contain(&root, &host)?;
    Ok(Resolved { access, root, host })
}

// ...

fn contain(root: &Path, host: &Path) -> Result<(), ShareError> {
    if host.starts_with(root) {
        Ok(())
    } else {
        Err(ShareError::Escape)
    }
}
```
*Listing 18-8. Canonicalization makes symlink targets visible before the containment test (`crates/coco-core/src/drivewire/share/path.rs`, lines 157–169 and 268–274).*

> **Warning:** There is a remaining check-to-open race. Another host process can replace a symlink after canonicalization and before CoCoVM opens the path. The guest services cannot create symlinks, which narrows the opportunity, but the code documents rather than conceals the gap.

Open files also acquire leases from a process-wide registry. Many VMs may hold read leases on one file. A write lease from one VM conflicts with every read or write lease from another; leases belonging to the same VM do not conflict. Unix identifies a file by device and inode, so hard links share the lease. Other platforms use the canonical path, where distinct hard links are not recognized as one file. Processes outside CoCoVM are beyond the registry.

Blocking filesystem work runs on one worker per VM. Submission never waits for queue space. The default request queue and completion queue each hold 16 entries, with one active worker, so at most 33 operations can be outstanding. A result is limited to 4,096 bytes, and polling takes at most eight completions at a time. Reset and suspend cancel results by generation without making the emulation thread wait for an old system call to return.

This design separates two kinds of backpressure. The host executor bounds requests and results; the serial channel bounds bytes. A directory with too many entries, a file read with too large a response, or a guest that stops consuming output cannot turn into unbounded memory growth.

TODO(screenshot): Capture the **DriveWire** tab of a machine's settings with at least one disk image and two host shares configured, including one read-only share; crop to the settings window as Figure 18-5.

*Figure 18-5. The CoCo can use a disk image and two shared folders. One share is read-only.*

TODO(screenshot): Capture a running NitrOS-9 shell after `dw server dir` lists the contents of a configured host share, with the command and successful listing visible; crop to the VM window as Figure 18-6.

*Figure 18-6. The guest lists a directory on the host through DriveWire.*

## Printing Is Another Queue

NitrOS-9's `/P` DriveWire driver sends opcode `$50` and one data byte for each character. When the last path closes, opcode `$46` flushes the accumulated job. Neither operation has a reply, so printing cannot stop the guest to ask for more room.

CoCoVM can discard completed jobs, write one file per job to a folder, or route them into the VM's ordinary printer port. Off is the default: enabling DriveWire never creates files or prints without a separate choice. Folder output can preserve raw bytes in a `.prn` file or convert CR LF and lone CR to host newlines in a `.txt` file. A `create_new` open prevents two VMs from overwriting one another's output.

Memory and waiting work are bounded. An open job splits at 1 MiB, with numbered parts, and at most 16 finished jobs or parts may wait for folder output. A full queue drops and counts the new job because the wire provides no flow-control response. A flush with no bytes creates no output. Machine reset or stop marks an unflushed job incomplete; a protocol reset keeps it, matching a printer service that outlives one DriveWire handshake.

A failed folder write keeps its job at the front of the queue and blocks repeated attempts to the same destination. A later completed job or an output change permits another attempt. Changing the folder or format redirects the queued job; changing output to Off discards it. If a partial file could not be removed after failure, the job remembers that path and refuses to create a duplicate beside it on retry.

```rust,ignore
/// A job that failed in `dir` as `format` waits for the next job or
/// output change while that is still the output; after a switch (of
/// folder or format), it follows the new output instead.
fn retry(&mut self, job: PrintJob, dir: &Path, format: PrintFormat) {
    if matches!(&self.output, PrintOutput::Folder { dir: current, format: current_format }
        if current == dir && *current_format == format)
    {
        self.blocked = true;
        self.queue.push_front(job);
    } else {
        self.deliver(job);
    }
}
```
*Listing 18-9. A failed print job remains available without becoming a busy retry loop (`crates/coco-core/src/drivewire/printer.rs`, lines 237–249).*

The open job belongs to serialized guest state, but finished jobs are host work and do not enter snapshots. Restoring a snapshot can continue collecting an unfinished guest job without delivering an already flushed job twice.

## Verification from Registers to Shells

The VHD tests begin with individual register semantics: drive selection and deselection, no readback from address latches, power-on and error status, EOF padding, image extension, wrapping logical addresses, MMU translation, and reentrant I/O. File-backed tests cover host failures and flushing. The strongest VHD test installs the required ROM and disk assets, boots NitrOS-9 EOU through an FD-502 bootstrap, reaches the shell on the VHD system image, and requires `dir /dd` to show `OS9Boot`, `CMDS`, and `SYS`. It runs both with the disk cartridge directly attached and in Multi-Pak slot 4.

DriveWire protocol tests feed exact bytes to the server. They check ordinary and extended reads, writes, big-endian fields, checksum failures, HDB-DOS remapping, timeout recovery, status polling, unsupported opcodes, host completion, cancellation, and backpressure. Channel tests exercise opening, closing, polling, block transfers, capacity, fairness, stale handles, reset, and restore. Command tests exercise parsing and exact reply bytes.

Filesystem tests use temporary roots. Path cases include `.` and `..`, invalid bytes, unavailable roots, in-root and escaping symlinks, dangling links, sorted and bounded directories, and creation through a contained parent. Two-machine tests prove sessions remain independent, a second VM cannot write a file the first has open, and Becker disk traffic continues while a share job waits. Named-object tests cover downward drive allocation, least-recently-used replacement, leases, HDB-DOS bypass, partial sectors, and reopening after restore. Printer tests cover parts, queue overflow, all outputs, failure retry, partial-file cleanup, reset, stop, suspend, and snapshot behavior.

Guest-level tests finish the chain. With assets installed, HDB-DOS boots to its BASIC prompt, `DIR` finds `AUTOEXEC.BAS` on a DriveWire image, and `SAVE "T"` changes a scratch image through sector writes. NitrOS-9 boots over the Becker port to a shell. Other tests redirect shell output into `/N1`, run `dw server dir` and `dw server list`, insert and eject an image, create and mount named objects, and send `/P` output to both a folder and the bit-banger printer.

Those boot tests return early when copyrighted ROMs or external disk images are absent. A passing test command without the assets proves the unconditional unit and integration paths, but not that a guest boot ran in that environment. The distinction belongs in any verification report.

The remaining boundaries are equally explicit. VHD's initial selection and flush-error status are emulator choices rather than measurements. DriveWire compatibility is checked against cited server and guest implementations, not electrical hardware. Share confinement retains the host symlink race, and file leases do not coordinate other processes. Virtual serial channels drop excess guest output because their wire has no flow control.

A VHD command moves one 256-byte sector through the guest memory map. DriveWire starts with the same 256-byte sector and grows into a host-services boundary: packet parser, channel multiplexer, command runner, path jail, lease registry, and print spool. Keeping those layers explicit lets the guest see a small machine while the emulator accepts the responsibilities of the much larger host behind it. [Chapter 19, *Printers, Serial Ports, and the Clock*](ch19-printers-serial-ports-and-the-clock.md) returns to the physical ports and timing devices that DriveWire partly replaces.
