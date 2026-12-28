# Performance

A virtual CoCo that misses its field deadline does not merely finish late. Its
audio queue can run dry, its window can stutter, and a second running machine can
make both problems worse. At the other extreme, an emulator that races through a
ROM loop at thousands of fields per second may still spend too much time decoding
unchanged previews or submitting the same texture to a GPU.

Performance therefore begins with a question, not a stopwatch: *which work are
we measuring?* CoCoVM uses one harness to run the emulation core without pacing
and another to drive the native application. The first isolates guest-machine
throughput. The second observes the host costs that a person actually encounters:
window updates, audio continuity, allocations, process resources, and operations
such as scrolling or saving a snapshot.

This chapter develops a measurement discipline around those two views. You will
see how CoCoVM makes workloads repeatable, counts allocation traffic without
allocating in the counter, and compares matched revisions without turning one
computer's timing into a universal promise. The resulting measurements identify
changes that mattered: reusable audio and display buffers, presentation and
preview caches, absolute deadlines, bounded resources, and a small bus fast path.
They also identify attractive changes that the evidence did not support.

## The Deadline Is the Product

An NTSC CoCo produces about 60 fields each second. A foreground VM must service
that cadence with enough margin for the host scheduler, the UI, audio callbacks,
and occasional operations outside the core. Four machines raise the aggregate
requirement to about 240 fields per second. Raw core throughput in the thousands
of fields per second is welcome headroom, but it is not the user-visible goal.

The audio queue makes this distinction concrete. CoCoVM keeps a bounded queue of
host samples. Emulation must replenish it before the device callback consumes the
available cushion. A machine that meets its average field rate can still produce
an audible gap after a long UI stall. Conversely, a background VM can run fields
on time while presenting its framebuffer less often. Field execution,
presentation, and audio service are related schedules, not one frame counter.

[Chapter 20](ch20-the-frontend.md) described how absolute host deadlines keep
those schedules aligned. The performance target behind that design has three
parts:

- maintain the configured field rate, including with several VMs;
- leave enough host time for audio callbacks and input; and
- avoid work when no emulated or animated output has changed.

This target rules out an easy but misleading optimization: slowing the guest to
make the host CPU number smaller. Every native comparison checks field progression
and audio counters alongside CPU. A lower CPU percentage accompanied by fewer
fields is not a win.

## Two Harnesses, Two Questions

Figure 26-1 shows the separation. The core harness boots a deterministic workload
and runs `Machine::run_field` as fast as the host permits. Its useful outputs are
fields per second, allocation counts, and checksums that protect the workload's
meaning. It does not create native windows or pace itself to real time.

The native harness starts the real desktop binary in a fresh process. It creates
an isolated machine library, controls a scenario through the application's
performance feature, and samples the owned process from outside. The application
records its own bounded counters while the observer records CPU, resident memory,
threads, and file descriptors. This includes framework and host behavior that the
headless loop cannot see.

![The headless core harness measures unpaced guest execution, while the native harness combines a paced desktop scenario with internal counters and an external process observer.](images/fig-26-01-two-harnesses.svg)
*Figure 26-1. The two harnesses answer different performance questions and meet only in their retained reports.*

The runner makes the default experiment explicit. Each scenario gets three fresh
processes, a three-second warmup, and a ten-second measurement window. Native and
core workloads come from separate allowlists.

```python
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WARMUP = 3.0
DEFAULT_DURATION = 10.0
DEFAULT_REPEATS = 3
MAX_WINDOW_SECONDS = 3600.0
EXIT_GRACE = 30.0
TERMINATE_GRACE = 2.0
PROFILE_SECONDS = 2
PROFILE_INTERVAL_MS = 1
FOCUS_WARMUP_FRACTION = 0.5
PERF_VM_WINDOW_TITLE = "Performance 0"
LIFECYCLE_SAMPLE_INTERVAL = 0.2
NATIVE_SCENARIOS = ("manager-idle", "basic-idle", "graphics", "paused", "suspended",
                    "background", "multi-vm", "tv", "dac", "cartridge", "saved-previews",
                    "printer", "snapshot", "lifecycle", "control-load")
CORE_SCENARIOS = ("basic-idle", "graphics", "dac", "cartridge")
```
*Listing 26-1. The runner fixes its default windows and separates native from core scenarios (scripts/perf/baseline.py, lines 20–35).*

Warmup removes startup, ROM boot, and initial capacity growth from a steady-state
claim. A fresh process prevents one repeat's caches, threads, or global state from
leaking into the next. Repeats expose ranges that a single precise number would
hide. Longer lifecycle runs use named transitions and sample equivalent recovery
points because a ten-second average cannot show whether each launch leaves another
thread behind.

The scenarios are small programs rather than arbitrary user sessions. `graphics`
writes changing pixels into a 320 by 192, 16-color mode. `dac` runs a tight guest
loop that changes the PIA DAC. `cartridge` writes synthetic stereo samples to an
Orchestra-90 model. Native scenarios add paused and suspended windows, four VMs,
TV processing, 500 saved previews, a 2,000-page printer roll, snapshot cycles,
lifecycle transitions, and concurrent local control clients. The fixture hashes
and machine configuration travel with each result.

That last detail is part of honesty, not bookkeeping. An earlier DAC guard wrote
the PIA while its data-direction register was selected and encoded a branch to
the wrong address. It was repeatable, fast, and did not exercise the intended
audio path. CoCoVM corrected the fixture and stopped comparing the corrected run
with the old silent loop. A benchmark is software; it needs the same behavioral
verification as the code it measures.

### Focus Is an Input

Desktop timing depends on which viewport is focused, which panel owns it, and
whether a window is minimized or merely covered. The native runner can keep the
application foreground or focus the first VM window by process identifier. It
records every verification and the viewport states at the end. The intentionally
background scenario activates Finder instead.

These observations do not prove physical visibility. egui exposes focus and
minimization, not general occlusion, and the original captures did not record
which viewport occupied the 60 Hz external panels or the 120 Hz internal panel.
Results with different focus histories or display topology remain separate. The
lesson applies beyond CoCoVM: if focus changes scheduling policy, focus belongs in
the benchmark input.

### Why CI Has No Stopwatch

CoCoVM tests workload correctness, deadline arithmetic, allocation-free paths,
and counter behavior in CI. It does not assert that a field completes within a
fixed number of host milliseconds. Shared runners change speed with load, compiler
versions change generated code, and operating systems schedule background work.
An absolute threshold either flakes or grows loose enough to miss a regression.

Performance comparisons instead build both revisions with the same profile and
instrumentation, alternate their run order, retain every repetition, and compare
medians with ranges. A result is attributable only when its matched workloads
have the same semantics. CI protects deterministic contracts; controlled captures
support timing claims.

## Count Work Without Creating More Work

Elapsed time says that a workload changed, but not what kind of work changed.
CoCoVM records field counts, UI and conversion durations, texture enqueue requests,
audio queue events, and allocation traffic. The timers use fixed-size histograms.
Their percentiles are bucket upper bounds, while event counts and recorded maxima
are exact.

Allocation traffic is especially useful for an emulator. A vector rebuilt on
every scanline can disappear in a CPU profile while still pressuring the allocator
thousands of times per second. The core harness wraps Rust's system allocator and
uses relaxed atomics so the act of counting does not allocate.

```rust,ignore
pub struct CountingAllocator;
static ENABLED: AtomicBool = AtomicBool::new(false);
static COUNT: AtomicU64 = AtomicU64::new(0);
static BYTES: AtomicU64 = AtomicU64::new(0);

fn record(size: usize, pointer: *mut u8) {
    if !pointer.is_null() && ENABLED.load(Ordering::Relaxed) {
        COUNT.fetch_add(1, Ordering::Relaxed);
        BYTES.fetch_add(size as u64, Ordering::Relaxed);
    }
}

// SAFETY: every allocation and deallocation delegates unchanged to System.
unsafe impl GlobalAlloc for CountingAllocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let pointer = unsafe { System.alloc(layout) };
        record(layout.size(), pointer);
        pointer
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        let pointer = unsafe { System.alloc_zeroed(layout) };
        record(layout.size(), pointer);
        pointer
    }
    unsafe fn realloc(&self, pointer: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let result = unsafe { System.realloc(pointer, layout, size) };
        record(size, result);
        result
    }
    unsafe fn dealloc(&self, pointer: *mut u8, layout: Layout) {
        unsafe { System.dealloc(pointer, layout) };
    }
}
```
*Listing 26-2. The core counter delegates allocation unchanged and records only successful requests (crates/coco-core/examples/perf/allocations.rs, lines 5–37).*

The harness resets its atomics after warmup, enables counting for the measurement
window, then disables counting before JSON serialization. It counts successful
allocation, zeroed-allocation, and reallocation requests and their requested
bytes. It does not count frees because the question is traffic, not live memory.
Resident memory comes from the external observer.

This boundary prevents a common category error. Requested bytes are not retained
heap. Neither number includes every native framework allocation, and neither says
anything about GPU memory. A 600 KiB cache can reduce hundreds of megabytes per
second of temporary allocation while increasing retained memory by exactly the
amount intended. Both observations can be true.

The desktop instrumentation is an opt-in Cargo feature. A normal build substitutes
inline empty functions for spans, texture events, and audio queue events:

```rust,ignore
#[cfg(feature = "perf")]
mod enabled;
#[cfg(feature = "perf")]
pub(crate) use enabled::*;

#[cfg(not(feature = "perf"))]
mod disabled {
    use super::Stage;

    pub(crate) struct Span;
    impl Drop for Span {
        #[inline(always)]
        fn drop(&mut self) {}
    }
    #[inline(always)]
    pub(crate) fn span(_: Stage) -> Span {
        Span
    }
    #[inline(always)]
    pub(crate) fn initialize() {}
    #[inline(always)]
    pub(crate) fn texture_enqueue(_: usize) {}
    #[inline(always)]
    pub(crate) fn audio_queue(_: usize, _: usize) {}
}
#[cfg(not(feature = "perf"))]
pub(crate) use disabled::*;
```
*Listing 26-3. Without the `perf` feature, the measurement interface compiles to empty operations (crates/coco-egui/src/perf.rs, lines 23–49).*

With the feature enabled, recording still remains off until a scenario starts.
The harness measured that distinction rather than assuming it was free. Disabling
allocation recording raised the original headless DAC result by about 1.1%.
Native BASIC CPU ranges with and without recording overlapped, so those captures
did not resolve a native cost. Instrumentation overhead is another measurement,
not a footnote to wish away.

## What Moved the Needle

The initial baseline separated costs that had previously been blended together.
Headless BASIC and graphics already requested zero Rust heap bytes in steady state,
at about 6,113 and 4,138 fields per second. The changing DAC and cartridge
workloads each made 524 allocations and requested 75,456 bytes *per field*.
Meanwhile, the native frontend processed about 90 VM updates for 60 fields each
second and repeatedly converted and submitted unchanged images. A library of 500
saved machines reached about 783 MiB sampled RSS. The measurements pointed to
several different fixes rather than one “make the emulator faster” patch.

### Reuse Storage at Field Boundaries

Audio event and producer buffers now retain capacity after warmup. The isolated
DAC and cartridge paths moved from 524 allocations per field to zero, and warmed
producer and callback probes also allocate zero. Their bitwise output checksum,
sample order, resampler phase, reset behavior, and queue bound remain unchanged.

In matched release captures, median unpaced DAC throughput rose 9.3%, from
4,817.0 to 5,263.2 fields per second. Cartridge throughput rose 8.1%, from
4,660.0 to 5,038.8. A counter-disabled control preserved the direction. Native
CPU did not show a matched improvement, so the evidence supports lower allocation
traffic and faster headless audio workloads, not a claim that the entire desktop
became cheaper or glitch-free.

Display processing applied the same idea at a larger byte scale. Reusable TV
scratch buffers process fixed geometry with zero allocations after warmup, while
a presentation cache skips conversion and texture enqueue when the framebuffer
and display settings have not changed. For BASIC RGB, texture enqueue requests
fell from 89.46 to 8.80 per second and whole-process allocation traffic fell from
70.83 to 23.53 MiB/s. For default TV, traffic fell from 280.27 to 90.42 MiB/s.
The cached source framebuffer and scratch buffers remain resident by design.

### Schedule the Work That Remains

Caching removes unchanged presentation work. Absolute deadlines prevent unrelated
UI events from asking for it again too soon. The scheduler tracks emulation service
and presentation separately, uses the VM viewport's focus state, and aligns VMs
with the same cadence to a shared epoch. Background service runs enough fields to
maintain its larger audio cushion while presenting less often.

The matched manager-focused captures preserve about 60 fields per second per VM.
One BASIC RGB VM falls from 19.71% to 4.21% of one CPU core; four RGB VMs fall
from 34.08% total to 11.19%. One default-TV VM falls from 27.02% to 5.51%; four
fall from 65.53% total to 16.24%. These are host observations for the recorded
focus state, not promises for every machine.

![Four paired bar charts compare one-machine CPU before and after display reuse and deadline scheduling for RGB and TV workloads.](images/fig-26-02-cpu-comparisons.svg)
*Figure 26-2. Matched comparisons show where display reuse and deadline scheduling reduced one-machine CPU on the measurement host; the two experiments use different revisions and must not be added.*

Figure 26-2 deliberately presents two matched experiments rather than a cumulative
staircase. Their revisions, focus histories, and display conditions differ. The
display-reuse comparison observed BASIC RGB at 20.77% before and 18.63% after,
and default TV at 30.67% before and 25.86% after. The later scheduling comparison
starts from its own 19.71% and 27.02% baselines. Adding the percentage reductions
would manufacture a result no capture measured.

### Bound Collection-Sized Work

The native scenarios found costs outside emulation. The original machine manager
decoded and retained all 500 previews. A 32 MiB estimated RGBA cache now keeps
near-viewport entries, attempts at most four decodes per update, rejects oversized
images, and negatively caches missing or invalid files. Peak sampled RSS fell from
782.97 to 172.59 MiB, and the maximum cold manager update fell from 180.66 to
2.71 ms. During beginning, middle, and end jumps, resident preview textures fell
from 500 to a range of 15–49.

The printer view received a visible-page cache rather than constructing widgets
for 2,000 pages on every update. Its CPU result fell from 24.36% to 5.23%, while
the cache retained three or four rasterized pages. A shared gamepad host removed
the per-VM backend that accumulated six threads during each old lifecycle cycle;
the measured thread envelope changed from 14–75 to 11–18 and stabilized after
warmup. These optimizations do not make the emulated CPU faster. They make the
application's resource use depend on what is active or visible instead of the
total history stored behind it.

### Optimize a Profiled Core Path

After the larger changes, fresh profiles still placed `SystemBus::read` at 11.7%
to 24.4% of core samples. Every supported RAM size is a power of two, and snapshot
restore validates the length. The physical-address path could therefore replace
integer remainder with a mask, `ram.len() - 1`, without changing MMU translation
or constant-page aliases.

The primary matched comparison measured a 4.4% BASIC improvement, from 6,279.5
to 6,554.6 fields per second. A separate alternating recheck measured 7.3% across
six runs per revision. Graphics improved 1.0% and cartridge 0.4%, but their ranges
overlapped; those workloads do not establish an improvement. One small arithmetic
change can matter in a hot bus path, but only the workloads whose evidence clears
the noise earn the claim.

## What Did Not Move It

Profiles also suggested masking inside the renderer. The experiment changed the
graphics median by 0.53%, inside overlapping ranges. It would have narrowed a
public renderer API that accepted arbitrary RAM slices, so CoCoVM discarded it.
A plausible micro-optimization with no resolved benefit and a real semantic cost
is not an optimization.

The baseline's small RAM-only snapshot round trips offered another useful
non-result. Their later median was 1.749 ms across 30 attempts. That evidence did
not justify moving the whole machine to a background worker, especially because
machine state includes main-thread-only ownership. Large media, slow storage, and
hashing were not in the fixture; they remain separate unanswered questions.

Several tempting conclusions also failed at the boundary of the instruments:

- CPU-side texture bytes count enqueue requests, not transfers performed by the
  renderer. They cannot establish GPU execution time or GPU memory use.
- UI scope durations end after CPU work and backend waits. They are not
  input-to-photon latency or native presentation timing.
- allocation counters measure Rust allocator traffic, not retained heap, native
  framework allocations, or GPU allocations.
- external process samples can miss short peaks, and recorded focus cannot prove
  that a window was physically visible.
- short audio captures can reveal missing frames but cannot guarantee that a
  workload will never glitch.

The missing quantities require native GPU captures, display instrumentation, or
longer targeted runs. They remain explicitly unavailable in the results. Replacing
them with UI callback counts or renderer requests would turn a useful proxy into a
false end-to-end claim.

## A Repeatable Optimization Loop

CoCoVM's performance work follows the same evidence discipline as hardware
verification in [Chapter 25](ch25-verifying-against-reality.md):

1. choose an observable workload and validate that it exercises the intended
   path;
2. record the configuration, focus state, build profile, inputs, and measurement
   boundaries;
3. collect a baseline with fresh processes, warmup, repeats, and retained raw
   results;
4. change one bounded source of work while preserving deterministic behavior;
5. run a matched comparison, including field progression, audio, and resource
   checks; and
6. state only the improvement that the ranges and instruments support.

This loop explains why the final story contains several kinds of success. Audio
and TV paths become allocation-free after warmup. Presentation and preview caches
trade bounded retained memory for far less repeated work. Deadline scheduling
keeps guest fields moving while reducing host callbacks. A measured bus operation
becomes cheaper. Renderer masking and a speculative snapshot thread do not ship.

The emulator still does not know its GPU time or input-to-photon latency, and its
remaining profiles show substantial renderer work that needs hardware-safe
attribution before a scanline cache is justified. Those are not blemishes to hide.
They are the next well-formed questions. Chapter 27 turns from runtime evidence to
the build and release pipeline that packages the same measured code for three host
platforms.
