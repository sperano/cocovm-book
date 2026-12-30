# Building, Packaging, and Releasing

Build CoCoVM from the source used in this book and open **About CoCoVM**.
The version reads `0.9.0`. Now open `CHANGELOG.md` and look *above* the entry
for that version. Under **Unreleased** you will find tools for stepping the
processor and reading its registers over MCP. Your copy already has the code
for those tools. How can you tell it apart from the download labeled
`v0.9.0`?

The distinction matters when someone reports a problem. Suppose a reader
can open the debugger on a laptop but a friend who downloaded CoCoVM
cannot find the button. Both see the same version. You could spend quite
a while comparing their machine definitions before discovering that one
of them built the program with an extra Cargo feature.

Keep the source revision and the build options alongside the version when
you try to reproduce a problem. Then ask how the program reached the
desktop. A Linux binary that starts from your shell can still fail to start
from the applications menu. On a Mac you can have a working executable
without a Finder icon. You can even have a working application on every
computer you own and leave someone else's processor out of the release.

We'll follow a build far enough to diagnose each of these cases. Along the
way we'll see why the last step in a release has to wait for the last
archive to arrive.

## Five Crates, One Version

Start in the emulator repository with the platform setup in `BUILD.md`.
On Debian or Ubuntu, for example, the gamepad dependency needs
`libudev-dev`. It supplies the `libudev.pc` file that `pkg-config` looks up.
If that lookup fails, you can have a working Rust compiler and still be
missing part of the desktop build.

From the workspace root, run `cargo build --release -p coco-egui`. The
`-p` selects the package. Its `[[bin]]` entry in
`crates/coco-egui/Cargo.toml` gives the program a shorter name. Look for
`target/release/cocovm` on macOS and Linux or `target/release/cocovm.exe`
on Windows. The release workflow adds a target to the command, so look
one directory deeper there, under `target/<target>/release/`.

[Chapter 3, *The Shape of an Emulator*](ch03-the-shape-of-an-emulator.md)
introduced the five packages. The two processors, the machine, the desktop
application, and even the helper that finds test assets take their version
from the same place.

```toml
[workspace.package]
version = "0.9.0"
license = "GPL-3.0-or-later"
```
*Listing 27-1. The workspace defaults (`Cargo.toml`, lines 11–13).*

Each member opts in with `version.workspace = true`. Only two members
also inherit the license. You can check both decisions without compiling
anything. Run `cargo metadata --no-deps --format-version 1` and look at
`name`, `version`, and `license` in each object in `packages`. Cargo has
already resolved the inheritance for you. Keep that output handy for
Figure 27-2.

The version reaches the running program by two routes. In
`crates/coco-egui/src/about.rs`, the compiler joins the word *Version*
and Cargo's package version into a string. In
`crates/coco-egui/src/update.rs`, the program needs a number it can
compare with the latest published release.

```rust,ignore
/// The version this binary was built as.
pub(crate) fn current_version() -> semver::Version {
    semver::Version::parse(env!("CARGO_PKG_VERSION")).expect("Cargo package versions are semver")
}
```
*Listing 27-2. Reading the version compiled into the executable (`crates/coco-egui/src/update.rs`, lines 77–80).*

The `env!` macro gets its value at compile time. You can move the binary
out of the source tree and the answer travels with it. At the other end
of the comparison, `parse_release` strips a leading `v` from the release
tag and parses the rest. The update check offers a release when its
version is greater than `current_version()`. Two builds that both report
`0.9.0` compare equal even if one contains another month of work.

### Choose What Goes into the Program

A Cargo *feature* is a switch a package author gives you when you compile
the package. Look at `[features]` in `crates/coco-egui/Cargo.toml`. Both
`debug-ui` and `perf` have empty lists. That means enabling either one
pulls in no further features through that list. Each name still controls
which Rust code the compiler sees.

Try `cargo run -p coco-egui --features debug-ui` on a desktop. Start a
VM and look for the **Debug** tile described in [Chapter 23, *The Debugger*](ch23-the-debugger.md). Build again without the feature and the toolbar loses
that tile. You can follow the conditional compilation in
`crates/coco-egui/src/chrome/toolbar.rs`. Changing the optimization level
alone will never bring it back.

For the native measurements in [Chapter 26, *Performance*](ch26-performance.md), the command in `performance/README.md` selects both
`--release` and `--features perf`. One chooses how to optimize the
program, the other compiles in the instruments. In
`crates/coco-egui/src/perf.rs` you can see what replaces them in an
ordinary build. The caller can still open a timing span, but dropping
the span does nothing. The release workflow selects neither frontend
feature.

Now look at the build from the machine crate's point of view.
Consider what has to happen when you suspend a machine in the middle of
a BASIC program. The snapshot needs the program counter and registers
along with the rest of the machine state. A program using the MC6809
to trace instructions against a flat array of bytes may never save a
machine.

```rust,ignore
#[cfg_attr(feature = "serde", derive(Serialize, Deserialize))]
#[derive(Debug, Clone, Default)]
pub struct MC6809 {
    pub a: u8,
    pub b: u8,
    pub x: u16,
    pub y: u16,
    pub u: u16,
```
*Listing 27-3. The beginning of the processor state (`crates/mc6809/src/lib.rs`, lines 155–162).*

Read the first line as an instruction to add an attribute when the
condition holds. With `serde` enabled, the compiler generates the code
to serialize and deserialize the processor. The second line applies in
either build. Both processor manifests make the Serde dependency optional.
Open `crates/coco-core/Cargo.toml` and you'll find `features = ["serde"]`
on both dependency lines. If you use either processor on its own, you can
leave Serde out. Build CoCoVM and the machine selects it for you.

### Leave Room to Debug

If you're tracking a missed breakpoint, you may want to stop inside the
frontend and inspect the address you entered. While you work your way to
that breakpoint, the virtual machine still has to run. The comment above
the profile settings in `Cargo.toml` records the cost of an unoptimized build.
Running a machine at 60 Hz occupied an entire host core.

```toml
[profile.dev.package."*"]
opt-level = 2

[profile.dev.package.coco-core]
opt-level = 2

[profile.dev.package.mc6809]
opt-level = 2

[profile.dev.package.tms7000]
opt-level = 2
```
*Listing 27-4. Optimizing selected packages during development (`Cargo.toml`, lines 22–32).*

The wildcard covers dependencies outside the workspace. That's why the
next three entries have work to do. They put the machine and its two
processors at level 2 as well. The frontend keeps Cargo's ordinary
development settings. You can step through the code that handles a click
while the loop that executes guest instructions gets optimized.

If the bug takes you into the processor itself, try
`cargo build -p coco-egui --config 'profile.dev.package.mc6809.opt-level=0'`.
This replaces one setting for one invocation. You can now follow the
instruction handler in a host debugger. Go back to the matched builds
from [Chapter 26](ch26-performance.md) before drawing conclusions about field time.

## Getting onto the Desktop

One way to see where a platform puts its application icon is to ask when
you can change it. On a Mac you can wrap an existing executable in a new
bundle. On Linux you can install a new set of icons alongside an existing
program. On Windows the icon goes into the executable during the build.

### macOS and the Two Copies of the Executable

The script `packaging/macos/bundle.sh` takes a binary, a version string,
and a destination such as `build/cocovm.app`. Open that directory and
you'll find the executable in `Contents/MacOS/cocovm`. How does Finder
know where to look?

```sh
  <key>CFBundleIdentifier</key><string>com.sperano.cocovm</string>
  <key>CFBundleExecutable</key><string>cocovm</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>CFBundleVersion</key><string>$VERSION</string>
```
*Listing 27-5. Part of the property list written by the shell (`packaging/macos/bundle.sh`, lines 22–26).*

The shell expands `$VERSION` as it writes `Contents/Info.plist`. The
workflow takes that value from the tag by removing the leading `v`. Here
we have a second source for a displayed version. If you supply the wrong
argument to a local bundle build, Finder and **About CoCoVM** can disagree.
The script runs `plutil -lint` on the property list. Both version strings
can be perfectly well formed and still disagree with the executable.

Finder also needs `Contents/Resources/cocovm.icns`. For each of five
sizes from 16 through 512 pixels, `sips` writes a square image at that
size and another at twice the resolution. Then `iconutil` combines them.
The Dock gets its image from the same macOS artwork embedded in the
application. As `packaging/README.md` explains, the repository already
contains the padded, rounded image. You need ImageMagick to regenerate
that artwork when it changes. The bundle script can work from a checkout
with the macOS tools alone.

The release workflow takes over here. It imports a Developer ID
Application identity into a temporary keychain and signs the app with
`codesign`, enabling the hardened runtime and requesting a secure
timestamp. It zips the bundle for submission to Apple's notarization
service and waits for `notarytool` to return a verdict.

There is a small trap in that wait. The workflow comments record that an
older `notarytool` can exit successfully with an `Invalid` result. The
script reads the JSON status and requires `Accepted`. On rejection it
requests the log using the submission ID and fails the job. That gives
you the reason for the rejection at the point where it happens.

On acceptance, `stapler` attaches the ticket to the app. The workflow
puts the app and a link to `/Applications` in a disk image and signs the
image. It also reaches back *inside the signed bundle* for the command-line
tarball. Why take that copy when Cargo's output is still sitting in
`target`? The workflow comment explains that the ticket covers the code
hash. The signed executable in the tarball can pass Gatekeeper's online
check too. A bare executable has nowhere to staple the ticket.

### Linux and the Missing Search Path

On Linux, `packaging/linux/stage.sh` gathers the binary, the desktop
entry, the icon tree, and `install.sh` into a directory for the compressed
tar archive. You can run the extracted binary directly. To launch it by
name from the desktop, there's one more detail to settle. Where will you
keep it after you delete the unpacked directory?

```sh
# Launchers do not search PATH the way a shell does, so point Exec at the
# installed binary.
mkdir -p "$APPLICATIONS_DIR"
sed "s|^Exec=cocovm\$|Exec=\"$BIN_DIR/cocovm\"|" "$HERE/cocovm.desktop" \
    > "$APPLICATIONS_DIR/cocovm.desktop"
```
*Listing 27-6. Giving the launcher a path at installation time (`packaging/linux/install.sh`, lines 17–21).*

By default the installer copies the program to `~/.local/bin/cocovm`.
It resolves the installation prefix to an absolute path first. The
`sed` command then replaces the entire `Exec=cocovm` line and puts
quotes around the path. The icon keeps its short name, `Icon=cocovm`.
The installer places the PNGs under `share/icons/hicolor` by size and
tries to refresh the desktop and icon caches if the tools are present.
A failed cache refresh can delay the appearance of the entry.

Try this in a freshly unpacked Linux archive. Run
`./install.sh "./trial install"` and read
`trial install/share/applications/cocovm.desktop`. Find the space in
the `Exec` path and check where the closing quote falls. Move the
whole trial directory and read the entry again. You can now predict
which file the launcher will try to run and why the installer needs
to know the final destination.

### Windows and the Build Host

On Windows, look inside the ZIP file. Alongside the license and notices
there's a single `cocovm.exe`. The point at which the icon joined it is
easy to miss.

```rust,ignore
fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    #[cfg(windows)]
    windows_resources();
}
```
*Listing 27-7. Selecting the Windows resource compiler (`crates/coco-egui/build.rs`, lines 6–10).*

A Cargo build script runs on the *host*, the computer doing the compiling.
The *target* is the computer that will run the result. Suppose you
compile for Windows on a Linux host. Which computer does the
`#[cfg(windows)]` in Listing 27-7 describe? The script itself is a Linux
program in that case. The call disappears, and the resulting Windows
program lacks the application icon.

The release workflow builds on Windows. There `windows_resources` asks
`winresource` to embed `assets/cocovm.ico` and a version resource with
the product name, file description, original filename, and license
string. The script tells Cargo to rerun it when the icon changes. A
resource compiler error stops the build. You can diagnose a missing
icon by checking the build host before you start looking for a missing
file in the archive.

## Releasing One Commit

Follow the version from the opening through Figure 27-1. At the book's
revision, the workspace still says `0.9.0` and the new debugger tools
are under **Unreleased**. A release needs a new number and a decision
about which commit carries it.

![Five builds attach their files to one draft before publication.](images/fig-27-01-release-pipeline.svg)
*Figure 27-1. Five builds attach their files to one draft before publication. The two Mac builds each contribute a disk image and a tarball.*

### From Changelog to Tag

The procedure in `.claude/skills/release/SKILL.md` starts with the
changes since the last tag on the main branch. Read them as someone
with a machine saved on disk. If you can now single-step that machine
from an MCP client, you want to know that it must be paused first.
The **Added** entry in `CHANGELOG.md` tells you exactly that. A list of
Rust modules that changed would leave you to discover it by experiment.

The release pull request gathers the notes under a dated version
heading, leaves an empty **Unreleased** heading above it, and updates
the workspace version and the workspace entries in `Cargo.lock`. The
new version must exceed the current one, the existing version tags,
and the published releases. With the notes already under **Unreleased**,
the release script takes them from there. Supplying a second set of
notes would give the script two answers to the same question, so it
refuses the combination.

Once the change lands, the release script checks the manifest, lockfile,
and changelog at the chosen commit. It runs `cargo test --workspace --locked`
there. The lockfile has to work as committed. Remember the asset-backed
tests from [Chapter 3](ch03-the-shape-of-an-emulator.md) when setting up that checkout. The CoCo 3 boot
smoke tests need `coco3.rom` even though the source tree contains no
copy of it.

A passing run lets the script create or update a private draft release
with the full commit ID and the notes. The branch can move on while
the draft waits. At approval the owner runs the validation again,
including the tests, at the draft's commit. The owner pushes an
annotated tag of the form `vX.Y.Z` at that commit. Now the build
machines have a common name to check out.

### What Happens When One Build Fails?

Open `.github/workflows/release.yml`. The tag push starts a *matrix*,
one instance of the build job for each host and target pair. Each
instance checks out the tag, builds the desktop package for its target,
and uploads its files to the draft. The workflow can create the draft
if it's missing. The locked workspace test run belongs to preparation
and approval. The matrix runs the packaging builds.

Suppose the Intel Mac build finishes first and the Windows resource compiler
fails a minute later. With `fail-fast: false`, the other jobs can still
complete. You might find both Mac disk images and tarballs and both
Linux archives on the draft. The Windows ZIP is missing. The last job
has `needs: build`, so a failed matrix leaves the draft unpublished.

While the release is a draft, the owner can rerun the workflow with
the existing tag as its input. The checkout step still selects the
tag's commit. That helps with a temporary runner failure. If you
repair `build.rs` on the main branch, you can predict why running the
same tag again still compiles the old script.

Publication closes that opportunity. CoCoVM uses immutable releases.
Once published, the release accepts no more files, and even deleting
it cannot make the tag name available for another publication. If you
publish the partial draft by hand, the Windows fix has to go into a
new version. In the normal workflow, only the `publish` job makes the
draft public. It waits for all five targets, so a reader who sees an
update offer can find a download for their platform.

## What Travels with the Binary?

Open the Linux tarball again and look beside the executable. The
workflow copies `LICENSE` and `NOTICE.md` into the staging directory.
It does the same for the Windows ZIP, the Mac command-line archive,
and the disk image. To see why the notice takes more space than the
license field in **About CoCoVM**, follow two pieces of emulated
hardware through Figure 27-2.

![The frontend and machine inherit the workspace license, while the processors and test helper declare their own terms.](images/fig-27-02-licenses.svg)
*Figure 27-2. The frontend and machine inherit the workspace license, while the processors and test helper declare their own terms. The expressions come from Cargo's package metadata.*

### A Processor and a Table

Suppose you want the MC6809 for a single-board computer of your own
design. You can supply a bus and use `mc6809` under either the MIT
or the Apache 2.0 license. The direction of the dependency matters.
The machine brings in the processor. The processor has no reason to
bring in the GPL machine to read a byte from your board.

Now try the TMS7040 in the Sound/Speech Cartridge from
[Chapter 14, *Sound Chips and Synthetic Speech*](ch14-sound-chips-and-synthetic-speech.md).
`crates/tms7000/Cargo.toml` puts parentheses around the same choice
and adds `AND BSD-3-Clause`. You can choose MIT or Apache 2.0
for the project's own code. The crate also includes a port of MAME's
TMS7000 processor and disassembler. Both choices keep the BSD terms
for the port.
`crates/tms7000/NOTICE` carries the text and credits hap and Tim Lindner
for the processor and Tim Lindner for the disassembler.

Even a test can introduce a dependency. The processor tests use
`cocovm-test-assets` to find external inputs. Its manifest explains
why the helper opts into the same permissive choice as `mc6809`.
You can take the processor and its tests together without pulling in
the emulator.

For the other example, trace a color back to
`COMPOSITE_PALETTE` in `crates/coco-core/src/gime/palette.rs`.
The machine crate inherits the workspace GPL license. The particular
numbers in that table have a history of their own. `NOTICE.md` traces
them to Nathan Woods's `gime_device::get_composite_color` in MAME's
`src/mame/trs/gime.cpp`. It also identifies the fonts and the artifact
decoder. Carrying those credits and the BSD terms in the package
keeps that history available to someone who has only the download.

### The First Boot

There is one more set of bytes to account for. The MC6809 needs a
program to run after reset. Where in the archive is Color BASIC?

On a fresh installation, `missing_assets` in
`crates/coco-egui/src/startup.rs` checks for images, ROMs, and
cartridges. If files are missing, the manager opens the asset dialog
and asks before it downloads the separate bundle. Canceling exits
the application. On Linux and macOS the ROMs go under
`~/.local/share/cocovm/assets/roms/`. The Tandy and Microsoft ROMs
remain copyrighted by their owners and stay outside the source
repository and the release archives. When you choose the NitrOS-9
Ease of Use template, **New Machine** offers a separate download for
its disk images.

That leaves you with a useful way to test a package. Try it in a
fresh user account. A developer's existing ROM directory can hide
the whole first-run path. Start from the desktop launcher, watch for
the asset prompt, and once the assets are installed, open **About
CoCoVM**. Compare the version with the tag and look for the controls
you expect from the features you built.

We started with two programs that gave the same answer in that
window. You can now follow the differences back to a particular
checkout, the features Cargo selected, and the files the host installed.
When you finally see the BASIC prompt, the same processor you
could test against an array of bytes in [Chapter 3](ch03-the-shape-of-an-emulator.md) is running a machine
on someone else's desk.
