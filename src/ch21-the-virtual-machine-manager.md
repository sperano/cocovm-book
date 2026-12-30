# The Virtual Machine Manager

Suspend a CoCo 3 at a BASIC prompt, close its window, and quit CoCoVM. When you start the application again, the manager shows the machine as **Suspended**. Open its TOML file and look for the word “Suspended.” Where did the manager get that label?

The file describes what to build at the next cold start. A separate data folder holds the disks and the checkpoint you wrote when you clicked **Suspend**. The manager uses that checkpoint and the presence of a live VM to decide which label you see. Try following those files through a cold start, a suspend, and a resume. The most interesting step comes when the manager has restored the machine but cannot delete the checkpoint.

## Two Roots, One Machine

CoCoVM separates *configuration* from *data*. On Linux and macOS, `etcetera` selects XDG-style roots: `~/.config/cocovm` for configuration and `~/.local/share/cocovm` for data. macOS uses those paths deliberately rather than `~/Library/Application Support`, keeping the editable files where command-line users expect them. On Windows, the native strategy puts the application tree below `%APPDATA%\spe\cocovm`.

Look under the configuration root for the first three entries below and under the data root for the rest.

- `config.toml` holds global application settings.
- `machines/<slug>.toml` holds one saved machine definition.
- `templates/<slug>.toml` holds one reusable definition and its description.
- `assets/` holds downloaded ROMs, cartridges, and welcome images.
- `machines/<slug>/` holds that machine's relative media, suspended checkpoint, thumbnail, and machine-owned output.
- `templates/<slug>/` holds relative media copied with a template.
- `save-states/slot-1.ccstate` through `slot-5.ccstate` are the five quick-state files shared by VM windows.

![CoCoVM separates editable definitions from downloaded and machine-owned data, using XDG roots on Linux and macOS and the native application-data root on Windows.](images/fig-21-01-directory-layout.svg)
*Figure 21-1. CoCoVM separates editable definitions from downloaded and machine-owned data, using XDG roots on Linux and macOS and the native application-data root on Windows.*

The file stem is the machine's *slug*: a lowercase identifier made from the display name, such as `coco-3-disk-basic`. The name may later change, and a rename moves the definition and artifact directory together, but the running window uses a separate session identifier so an edit does not accidentally create a second viewport. When a new slug is chosen, the manager checks both roots. A forgotten artifact directory counts as occupied even if its TOML file is gone; otherwise a newly created machine could inherit an old disk or suspended state.

Relative paths are what bind the roots. A definition containing `disk0 = "disk0.dsk"` resolves it beneath `data/machines/<slug>/`. An absolute path remains absolute. This lets a machine own ordinary disks while still referring deliberately to a large host file elsewhere. Templates use the same rule under their own data folder, then copy owned relative media when a machine is created from them.

```rust,ignore
/// Directory holding every machine definition file (`config_dir()/machines`).
/// `None` when no home directory can be determined; not created here — [`save`] creates it on
/// demand.
pub fn machines_dir() -> Option<PathBuf> {
    paths::config_dir().map(|dir| dir.join("machines"))
}

/// Resolve one `[media]` path: absolute paths pass through; relative paths
/// resolve against this machine's artifact directory, `data_dir()/machines/<slug>`,
/// falling back to the process's current directory if no data directory exists.
pub fn resolve_media_path(raw: &str, slug: &str) -> PathBuf {
    let path = Path::new(raw);
    if path.is_absolute() {
        return path.to_path_buf();
    }
    match artifacts_root() {
        Some(root) => root.join(slug).join(path),
        None => path.to_path_buf(),
    }
}

/// Root of every machine's artifact directory (`data_dir()/machines`);
/// artifacts live under `<root>/<slug>`. Split out so tests can inject a temp dir.
pub fn artifacts_root() -> Option<PathBuf> {
    paths::data_dir().map(|dir| dir.join("machines"))
}
```
*Listing 21-1. Definition files and machine artifacts occupy parallel roots, while relative media belongs to one slug (`crates/coco-egui/src/machine_def.rs`, lines 232–257, excerpted).*

Look at the `None` arm in Listing 21-1. Without a data root, a relative disk path resolves against the process's working directory. **Suspend** and **Resume** both report the missing directory because they need a permanent home for the checkpoint.

For a definition you can edit, open [Appendix C, *Machine Definition File Reference*](appendix-c-machine-definition.md).
Look for `disk0` in the example. Which table holds the disk in the
floppy drive, and which holds the one on the server?

## A Definition Is Not a Core Configuration

A machine definition is a versioned data-transfer object, or DTO. It resembles the core's `MachineConfig`, but it is intentionally not the same Rust type. Internal names and representations can change without silently changing a user's TOML. The file uses stable spellings such as `coco3`, `512k`, `ntsc`, and `mc6847t1`; conversion into core types happens only after parsing.

The top level begins with `schema`, `name`, and an optional creation date. Its sections then divide responsibility:

- `[hardware]` chooses the CoCo variant, RAM, video standard, display, VDG, and an optional explicit system ROM.
- `[media]` names floppy, VHD, and tape images.
- `[drivewire]` enables the service and names disks, host shares, named-object service, and printer output.
- `[peripherals]` describes the cartridge port, including an FD-502, Multi-Pak Interface, ROM Pak, or other supported cartridge tree.
- `[ports]` chooses a host destination for the built-in serial port.
- `[ui]` keeps keyboard, joystick, high-resolution interface, and television presentation choices.
- `[stats]` stores cumulative powered-on seconds and the number of cold starts.

![A machine definition separates identity, cold hardware, host files, attached devices, preferences, and durable counters; runtime status is absent.](images/fig-21-02-machine-definition.svg)
*Figure 21-2. A machine definition separates identity, cold hardware, host files, attached devices, preferences, and durable counters; runtime status is absent.*

```rust,ignore
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MachineDef {
    /// Must equal [`CURRENT_SCHEMA`] to load; see that constant's doc.
    pub schema: u32,
    /// Display name — the manager list row's title.
    pub name: String,
    /// ISO creation date. Missing or malformed values sort after valid dates.
    #[serde(default)]
    pub created: Option<String>,
    pub hardware: HardwareDTO,
    #[serde(default)]
    pub media: MediaDTO,
    #[serde(default)]
    pub drivewire: DriveWireDTO,
    #[serde(default)]
    pub peripherals: PeripheralsDTO,
    #[serde(default)]
    pub ports: PortsDTO,
    #[serde(default)]
    pub ui: UIDTO,
    /// `[stats]` section — see [`StatsDTO`]. Read-only from the form's point
    /// of view; only `manager::lifecycle` writes it.
    #[serde(default)]
    pub stats: StatsDTO,
    /// Keys the loader (`io::load_one`) found in the source file but doesn't
    /// know about (top-level, and one level into each known section) — the
    /// same set it warns about using `tracing::warn`. Never serialized itself
    /// (`#[serde(skip)]`); [`save`] merges it back into the freshly-written
    /// TOML so a Save from a build that doesn't yet understand a forward-
    /// compat key (or a user's hand-added key/comment-adjacent entry) can't
    /// silently erase it. Empty for definitions built in-memory
    /// (`from_config`), so equality/dirty-checking between two such drafts
    /// is unaffected.
    #[serde(skip)]
    pub unknown: toml::Table,
}
```
*Listing 21-2. The persisted DTO mirrors the file instead of exposing the core's runtime configuration as a file format (`crates/coco-egui/src/machine_def.rs`, lines 68–103, excerpted).*

That boundary gives the loader one place to reject impossible combinations. `to_machine_config` converts the hardware values and invokes the core's validation before a VM is launched. Manager-specific checks run beside it. HDB-DOS requires a CoCo 3. DriveWire's Becker port cannot coexist with the Games Master Cartridge at `$FF41`. A Multi-Pak must contain exactly four slots, its switch must select slot 1 through 4, and at most one Deluxe RS-232 Pak may occupy the tree because all of them would decode the same ACIA at `$FF68`–`$FF6B`. DriveWire share names, named-object selection, and printer conflicts are checked as part of the same load surface.

An invalid definition is fatal at application startup rather than becoming a partly usable row. This choice keeps the list invariant strong: every `MachineEntry` contains a definition the manager can understand and the core can build. Templates are less severe. A broken template is skipped with a warning because it is a starting point, not the durable record of an existing machine.

Schema versions and unknown keys follow different policies. A schema number other than the current value is fatal; it may describe a shape this build cannot interpret safely. An unknown key inside the known parts of the document instead produces a warning and is copied into `MachineDef::unknown`. Saving later merges it back. This preservation covers the top level, known sections, and the explicitly handled nested DriveWire printer table. It lets an older build edit a field it understands without erasing a newer build's neighboring field.

```rust,ignore
/// Merge `unknown` (an [`extract_unknown`]-shaped table) into `table` so
/// keys this build ignored survive a Save. A table merges key-by-key into
/// the table already at its place, at every depth, rather than overwriting
/// it.
fn merge_unknown(table: &mut toml::Table, unknown: &toml::Table) {
    for (key, value) in unknown {
        match (table.get_mut(key), value) {
            (Some(toml::Value::Table(sub)), toml::Value::Table(extra)) => {
                merge_unknown(sub, extra);
            }
            _ => {
                table.insert(key.clone(), value.clone());
            }
        }
    }
}
```
*Listing 21-3. Unknown fields merge recursively into the freshly serialized known definition (`crates/coco-egui/src/machine_def/io.rs`, lines 162–177).*

The save itself writes a `.tmp` sibling and renames it over the definition. Unknown values are merged before serialization. Atomic replacement cannot make every filesystem failure disappear, but it prevents an interrupted write from leaving half a TOML document under the real name.

## Three States, Derived Rather Than Declared

The manager shows Powered Off, Running, and Suspended. None is written as a status key in the definition:

- A row is **Running** when it owns a live VM and is not marked suspended.
- It is **Suspended** when the suspended flag mirrors an existing `suspended.ccstate` file. Its paused VM window may still be open, or the live VM may already have been dropped.
- It is **Powered Off** when neither condition holds.

A debugger pause remains Running. Pause controls execution inside a live session; Suspend is a lifecycle transition that makes the session durable. At manager construction, the existence of `data/machines/<slug>/suspended.ccstate` seeds the in-memory suspended flag. The UI can then derive labels without polling the filesystem every frame.

![Powered Off, Running, and Suspended are derived from a live VM and the suspend checkpoint; each transition has explicit filesystem effects.](images/fig-21-03-lifecycle.svg)
*Figure 21-3. Powered Off, Running, and Suspended are derived from a live VM and the suspend checkpoint; each transition has explicit filesystem effects.*

Start launches the saved definition, not an unsaved edit draft, then increments the cold-start counter. Suspend takes a presentation snapshot for `thumbnail.png`, creates the artifact directory, writes `suspended.ccstate`, suspends the DriveWire host, pauses the VM, and folds the session's runtime into `[stats]`. If the state save fails, the transition stops: the VM remains Running.

Resume has a more demanding ordering because the checkpoint is both data and a state marker. If the paused VM still exists, no reconstruction is needed. If its window was closed, the manager launches a fresh VM, loads the checkpoint into it, and reapplies definition-owned high-resolution joystick choices after the snapshot replaces the bus. A failed load drops that fresh VM and leaves the checkpoint untouched.

Only after restore succeeds does Resume remove `suspended.ccstate`. If removal fails for any reason other than “not found,” the transition fails. A cold resume suspends and drops the newly restored VM again; a warm resume keeps its existing VM paused. In either case the row remains Suspended. Only successful checkpoint consumption restarts DriveWire, sets the VM running, and clears the suspended flag.

```rust,ignore
if let Err(e) = vm.load_state_from(&path) {
    vm.stop_drivewire_host();
    entry.vm = None;
    entry.launch_error = Some(e);
    return;
}
// ...
// NotFound still counts as consumed — the VM already holds the
// state, so there's nothing left to misreport Suspended.
if let Err(e) = fs::remove_file(&path)
    && e.kind() != std::io::ErrorKind::NotFound
{
    let entry = &mut self.entries[index];
    if cold {
        let vm = entry.vm.as_mut().expect("cold resume launched a VM");
        // The state file keeps the open print job; don't end it too.
        vm.suspend_drivewire_host();
        vm.stop_drivewire_host();
        entry.vm = None; // back to Suspended with the window closed
    }
    entry.launch_error = Some(format!("could not remove {}: {e}", path.display()));
    return;
}
let entry = &mut self.entries[index];
entry
    .vm
    .as_mut()
    .expect("alive or just restored")
    .resume_drivewire_host();
entry
    .vm
    .as_mut()
    .expect("alive or just restored")
    .set_running(true);
entry.suspended = false;
entry.launch_error = None;
```
*Listing 21-4. Resume consumes the checkpoint before it announces Running, and a failed cleanup rolls a cold restore back to Suspended (`crates/coco-egui/src/manager/lifecycle.rs`, lines 275–319, excerpted).*

Stop is the power switch. For a Running machine it folds runtime, asks devices to stop, flushes dirty media, and drops the VM. The VM is dropped even if the final flush reports an error; the error remains on the row. For a Suspended machine, Stop must remove the checkpoint before it can call the machine Powered Off. If it cannot, the row stays Suspended and the user can retry rather than seeing a label that the next application launch would contradict.

## Templates and a Safe First Run

A template is a machine definition with one extra top-level `description` plus a media folder of its own. CoCoVM seeds four built-ins:

- **CoCo 3 Disk BASIC**: 512K, RGB, an FD-502 with Disk BASIC 1.1, and a blank floppy.
- **CoCo 3 DriveWire (HDB-DOS)**: 512K, RGB, an FD-502 with HDB-DOS, and DriveWire enabled.
- **CoCo 2 Disk BASIC**: 64K, the MC6847T1, an FD-502 with Disk BASIC 1.1, and a blank floppy.
- **NitrOS-9 EOU**: a CoCo 3 whose boot floppy and VHD come from the downloaded Ease of Use images.

On first launch you see only the two Disk BASIC machines. Both can boot with the ordinary asset bundle and a blank disk. DriveWire starts with no server disks and NitrOS-9 needs a separate download.

Starter-machine seeding is a small transaction. If the machines directory already exists—even when empty—the manager leaves it alone, so deleting every starter does not make them return. On a true first run it takes a lock, checks again, writes definitions into a sibling staging directory, creates their blank media, and renames the complete directory into place. A crash cannot leave a half-seeded `machines/` directory that suppresses the remaining starters on the next launch. The lock serializes two instances that start together.

Built-in templates use stable IDs and a `.builtin-templates` record. Each ID is recorded after its template is written. A later release can add a new ID to existing installations, but an ID already recorded is never seeded again, even if the user deleted its file. Changes to a built-in likewise do not overwrite the user's copy. Once seeded, a built-in is an ordinary template that the Templates tab can rename or delete.

```rust,ignore
pub(crate) fn def(self, created: Option<String>) -> MachineDef {
    let config = match self {
        Self::CoCo3DiskBasic | Self::CoCo3DriveWire | Self::NitrOS9Eou => {
            MachineConfig::default()
        }
        Self::CoCo2DiskBasic => coco2_config(),
    };
    let mut def = MachineDef::from_config(self.name().to_string(), created, &config);
    let dos_rom = match self {
        Self::CoCo3DiskBasic | Self::CoCo2DiskBasic | Self::NitrOS9Eou => DosRom::DiskBasic,
        Self::CoCo3DriveWire => DosRom::HdbDosDw3,
    };
    def.peripherals.cartridge = CartridgeDTO::FD502 { dos_rom };
    if self.has_blank_disk() {
        def.media.disk0 = Some(blank_disk_file(BLANK_DISK_DRIVE));
    }
    if self == Self::NitrOS9Eou {
        // Relative, so they resolve in the template's media folder, and
        // in each machine's artifact dir, which gets a copy of them.
        def.media.disk0 = Some(EOU_BOOT_DISK.to_string());
        def.media.vhd0 = Some(EOU_SYSTEM_VHD.to_string());
    }
    if def.peripherals.cartridge.uses_hdbdos() {
        // What the form switches on when HDB-DOS is picked
        // (`MachineForm::default_drivewire_for_hdbdos`).
        def.drivewire.enabled = true;
        def.drivewire.hdbdos_mode = true;
    }
    def
}
```
*Listing 21-5. One constructor turns the four preset identities into ordinary machine definitions (`crates/coco-egui/src/manager/presets.rs`, lines 120–149, excerpted).*

Creating a machine from a template does not leave it coupled to the template. Relative media is copied into a newly claimed machine folder; absolute paths remain explicit shared references. A missing required file fails the copy, and cleanup removes the claimed destination. Folder traversal skips symlinked directories, preventing a link loop from turning a copy into an unbounded walk.

**Save as Template** reverses that process for a Powered Off machine. It snapshots the definition, resets its statistics, copies files owned by the machine's artifact folder, and omits suspended state, thumbnails, and print jobs. A Running or Suspended machine cannot be saved as a template because an attached disk may contain changes still held in the VM. Large copies move to a worker thread so the manager remains responsive. Replacing a same-named template writes the new one before deleting the old, keeping the last complete version until its replacement exists.

`TODO(screenshot): Capture Settings with the Templates tab selected, all four built-in templates visible, and the rename and delete controls readable.`

*Figure 21-4. The Templates tab after all four built-ins have been seeded.*

## Checking the Downloads

The first-run asset dialog appears when startup finds required files missing. The general bundle contains system ROMs, cartridge images, and welcome artwork. A worker streams a compressed tar archive into the asset directory while the progress bar reads an atomic byte counter. Connection and response-header timeouts cover the beginning of the request. During the download a stall guard fails after 60 seconds without a byte. A slow connection can take as long as it needs if the bytes keep arriving.

After extraction, the dialog runs the missing-assets inventory again. Success is not inferred from “the HTTP request returned OK.” If a newer build expects another ROM or cartridge manifest entry and an old bundle omits it, setup remains open with an error instead of closing and asking again on every launch.

For NitrOS-9 Ease of Use, open **New Machine**. The dialog offers a separate download of the EOU archive. CoCoVM keeps the images in the template's media folder. The downloader tries to take an exclusive lock on `.download.lock` before writing the partial files. If locking fails, it logs a warning and proceeds without the lock. Only `68EMU.dsk` and `68SDC.VHD` are retained; release notes and other archive entries are skipped.

Each selected image is first written with a `.part` suffix. A `HashingReader` feeds every byte—including the ZIP central directory after the last entry—into SHA-256. Only if the result equals the pinned digest are the two partial files renamed to their final names. A mismatch, missing member, extraction error, or rename error removes remaining partials. What happens if the first rename succeeds and the second fails? The first image stays in place. The next time the dialog checks for missing files, it still finds the second one missing.

```rust,ignore
pub(crate) fn unpack_eou(
    reader: impl Read,
    dest: &Path,
    sha256: &str,
) -> Result<(), Box<dyn std::error::Error>> {
    fs::create_dir_all(dest)?;
    let mut reader = HashingReader::new(reader);
    let verified = extract_images(&mut reader, dest).and_then(|()| {
        // The central directory follows the last entry; hash it too.
        io::copy(&mut reader, &mut io::sink())?;
        let digest = reader.into_hex_digest();
        if digest == sha256 {
            Ok(())
        } else {
            Err(format!("unexpected NitrOS-9 EOU archive (SHA-256 {digest})").into())
        }
    });
    let installed = verified.and_then(|()| {
        EOU_IMAGES.into_iter().try_for_each(|name| {
            let target = dest.join(name);
            fs::rename(partial_path(dest, name), &target).map_err(|e| path_error(&target, e))
        })
    });
    if installed.is_err() {
        for name in EOU_IMAGES {
            // Best effort: an image that was never written is already gone.
            let _ = fs::remove_file(partial_path(dest, name));
        }
    }
    installed
}
```
*Listing 21-6. EOU images keep partial names until the complete streamed archive matches its pinned digest (`crates/coco-egui/src/nitros9.rs`, lines 126–156, excerpted).*

> **Note:** The general bundle and the EOU archive make different promises. The bundle is checked by the expected files it installs; the EOU archive is checked byte-for-byte by a pinned SHA-256. ROM contents receive another, advisory validation in the manager.

## Seeing ROM Trouble Before Boot

The detail pane computes a ROM inventory from the saved definition using the same resolution rules a cold launch uses. Each row has a role, a path, and one of five outcomes:

- **Verified** means the bytes match a known manifest entry.
- **Unrecognized** means the file exists but its contents are not in the manifest. Patched and homebrew images remain legitimate.
- **Mismatch** means the file has a known dump's name but different bytes.
- **Missing** means a required image cannot be read.
- **Not installed (optional)** covers an absent optional ROM, such as the Deluxe RS-232 Pak EPROM.

The manifest is derived from the ROM knowledge used by the core. Recognition is advisory: a mismatch warns rather than forbidding a patched image. Missing required files still prevent the corresponding cold launch because there is nothing to load.

An explicit `[hardware].rom` wins and is read verbatim. Without one, a CoCo 3 uses `coco3.rom`. CoCo 1 and CoCo 2 need a composite image built from parts. The loader searches the supported Color BASIC names in preference order and places the selected 8K image at offset `$2000`. It searches separately for optional Extended Color BASIC and copies it at offset zero. If Extended BASIC is absent, that lower half is filled with `$FF`, the emulator's open-bus value. No Color BASIC image means there is nothing to boot.

This composition also explains why the ROM table shows separate Color BASIC and Extended Color BASIC rows for a CoCo 1 or 2, even though the bus ultimately receives one flat allocation. The detail pane reports the inputs the user can repair; the launch path constructs the representation the core needs.

`TODO(screenshot): Capture a selected machine's ROMs group with examples of Verified, unrecognized dump, differs from, missing, and optional-not-installed statuses visible if practical; otherwise show at least Verified, mismatch, and missing rows.`

*Figure 21-5. The ROM table reports each image's role, resolved file, and manifest status before a cold start.*

## Previews Without a Wall of Textures

Every row reserves a 4:3 screen-shaped rectangle. A Running machine can lend the manager its live framebuffer texture. A Suspended machine whose window has closed instead loads `thumbnail.png`, captured during Suspend after the normal television presentation chain. A Powered Off machine shows black. The detail pane uses the same preview source at a larger size, so one rule covers both list and inspection views.

Saved previews are caches, not state. A missing or undecodable PNG leaves the black placeholder and does not affect Resume. CoCoVM also refuses oversized replacements before decoding: saved previews are bounded to 640 by 480 with an 8 MiB decode allocation limit. At most four PNGs are decoded in one manager update, with visible rows taking priority over nearby prefetch rows.

Decoded saved previews share an approximate 32 MiB GPU budget. A deterministic least-recently-used pass evicts the oldest textures, preferring visible and selected rows because the current update touches them last. A failed first load becomes a negative-cache entry so a missing file does not hit the filesystem every frame. Evicting a successful texture preserves the knowledge that its file exists, allowing a later reload.

The black backing is also the letterbox. The manager draws previews at the emulator's target aspect rather than the raw framebuffer's pixel dimensions; a CoCo 3 framebuffer such as 640 by 240 contains non-square pixels and would otherwise appear twice as wide as intended. Television overscan changes texture coordinates, not the screen-shaped destination.

When no machine is selected, the right pane becomes a welcome surface. It chooses artwork from the downloaded images, preserves each image's own aspect ratio while fitting it into the available rectangle, and can cycle in filename order or randomly. A 400 ms crossfade keeps a change from flashing. The timer is armed only while the welcome pane is visible, so time spent editing a machine does not make an image change immediately on return.

`TODO(screenshot): Capture the manager at default size with three rows showing one Running machine with a live preview, one Suspended machine with its saved preview, and one Powered Off machine with a black preview; keep one row selected so its detail pane and status are visible.`

*Figure 21-6. The manager derives three lifecycle labels and chooses a live, saved, or black preview for each one.*

## Leaving Without Losing the Choice

An operating system close request cannot express “save this virtual machine first.” CoCoVM therefore cancels a running VM window's native close and asks what the user means. **Suspend and close** writes the checkpoint and closes the window while keeping the machine resumable. **Shut down** flushes media and powers it off, warning that unsaved work inside the guest is lost. Closing an already Suspended window needs no second question because its state is already on disk.

Quitting the manager applies the same choice per Running machine. The root close is intercepted during the UI update, before the framework reaches an exit callback that would be too late to cancel. The dialog keys choices by runtime session rather than row index, so a rename or sort cannot redirect an answer to another machine. If a machine starts while the dialog is open, reconciliation adds it and requires the new choice to be shown before confirmation can proceed.

Failures remain inside the dialog. Suspend errors leave the machine Running. Shutdown first preflights a media flush so an error does not throw away the VM that still owns dirty data. If later cleanup fails after Stop has already dropped a VM, the row changes to a retry-only shutdown choice. The manager approves application exit only when no failed choice remains.

When you retry, you see only the machines that still need attention. Each row keeps its error message and the action you can take.

## One Configuration, Four Layers

Per-machine definitions answer “what machine is this?” Global `config.toml` answers “how should this application behave?” It contains log level, MCP listener settings, download URLs, toolbar and status-bar presentation, welcome-image behavior, update checks, hotkeys, and manager sort order. CoCoVM seeds a commented reference file on first launch without overwriting an existing one. Settings saves edit it with `toml_edit`, preserving comments, then use the same temporary-file-and-rename pattern as machine definitions.

Every configurable command-line parameter follows the same precedence:

```text
command-line flag > environment variable > config.toml > built-in default
```
*Listing 21-7. How the manager chooses a setting when several sources supply it (in order of priority).*

Clap folds environment variables into the parsed CLI values, so `resolve` sees the first two layers as one `Option`. The code records whether that option was supplied in an `*_overridden` flag. This is not bookkeeping for its own sake. Suppose `COCOVM_LOG_LEVEL=debug` overrides a file containing `warn`. Saving an unrelated Settings field must not reconfigure the live subscriber to the file's lower-priority value. The dialog may update the file for a future launch, but an override-marked live value continues to win for this process.

```rust,ignore
pub(crate) fn resolve(cli: Cli, file: FileConfig) -> Config {
    let log_level_overridden = cli.log_level.is_some();
    let control_port_overridden = cli.control_port.is_some();
    let cli_eou_url = non_blank(cli.eou_url);
    let eou_url_overridden = cli_eou_url.is_some();
    let toolbar_icons_only_overridden = cli.toolbar_icons_only.is_some();
    let status_bar_icons_only_overridden = cli.status_bar_icons_only.is_some();
    let welcome_image_cycle_overridden = cli.welcome_image_cycle.is_some();
    let welcome_image_cycle_secs_overridden = cli.welcome_image_cycle_secs.is_some();
    let welcome_image_shuffle_overridden = cli.welcome_image_shuffle.is_some();
    let hotkeys = file.hotkeys();
    Config {
        log_level: cli
            .log_level
            .or(file.log_level)
            .unwrap_or(DEFAULT_LOG_LEVEL),
        log_level_overridden,
        control_port: cli
            .control_port
            .or(file.control_port)
            .unwrap_or(crate::control::DEFAULT_PORT),
        control_port_overridden,
        // ...
        check_for_updates: cli
            .check_for_updates
            .or(file.check_for_updates)
            .unwrap_or(DEFAULT_CHECK_FOR_UPDATES),
        hotkeys,
        manager_sort: file.manager_sort.unwrap_or(DEFAULT_MANAGER_SORT),
    }
}
```
*Listing 21-8. Resolution applies the same precedence independently and records which live settings came from a higher layer (`crates/coco-egui/src/config.rs`, lines 260–334, excerpted).*

The global file is stricter about typos than machine definitions: `deny_unknown_fields` makes an unknown setting a startup error. That difference matches the two formats. Machine definitions preserve forward-compatible neighboring data because users may move them between versions. A misspelled global key almost always means the requested application behavior would silently fail to happen.

Update checks are a client of this configuration, not an updater. When enabled, one background request asks GitHub for the latest published release, with a 15-second whole-request timeout. The response's tag must parse as a version, and its page URL must remain under CoCoVM's release prefix. A version newer than the running build produces a dismissible notice in the welcome pane and About window. CoCoVM downloads and installs nothing. A failed automatic check is logged quietly; a user-requested **Check for Updates…** may show its failure because the user is waiting for an answer.

## Verifying the Manager

Manager correctness lives in failure paths, so its tests do more than create a row and click Start. Machine-definition tests round-trip unknown fields, reject unsupported schemas, and exercise invalid combinations. Lifecycle tests simulate warm and cold resume, failed state restoration, failed checkpoint deletion, stale snapshot settings, and retry after cleanup. Preset and template tests start two seeding paths, preserve deletions, claim unique folders, copy owned media, and refuse a Save as Template once a machine starts.

Downloads are split so archive readers can be tested without a network. The stall guard receives controlled chunks and timeouts. In-memory ZIP fixtures test a valid EOU archive, wrong digests, missing images, and cleanup of partial files. ROM tests supply known, changed, unknown, and absent images. Thumbnail tests enforce decode and cache budgets. Headless UI tests then check the manager surfaces these states: settings, templates, ROM rows, lifecycle actions, and update notices.

Look closely at the test for a failed checkpoint deletion. If the row says **Running** while the file is still on disk, the next launch will show **Suspended** again. A lifecycle test has to check the label you see now and the file the manager will find after a restart.

## The Machine Between Sessions

You can now answer the question we started with. When you relaunch CoCoVM, the manager finds a definition under the configuration root and a checkpoint under the same slug in the data root. That checkpoint explains the **Suspended** label. [Chapter 22, *Save States*](ch22-save-states.md) opens `suspended.ccstate`, follows what serialization includes and excludes, and shows how ROMs, media, host handles, and scratch buffers find their way back into a running machine.
