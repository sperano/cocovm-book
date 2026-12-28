# The Frontend: Windows, Frames, and Real Time

A Color Computer thinks in fields. A modern desktop thinks in events, windows, audio callbacks, and monitor refreshes that may arrive at 60, 120, or some other number of times per second. If an emulator advances one field whenever its window redraws, moving the window to a 120 Hz display doubles the guest's speed. If it waits inside the UI callback until the next field, every other window becomes sluggish. If it runs too far ahead, the speakers reveal the mistake as a growing delay.

CoCoVM keeps those clocks separate. The desktop application owns the virtual machines and advances them on the UI thread, but wall-clock debt—not redraw count—decides how many fields they run. Absolute deadlines ask the host for service without busy polling. A small audio cushion absorbs ordinary scheduling jitter. Fast-forward temporarily replaces real-time pacing, yet returns to the event loop every 50 ms. By the end of this chapter, you will be able to trace one desktop update from host input to pixels and audio, explain why foreground and background machines remain close to real time, and follow keyboard, mouse, and gamepad input into the emulated hardware.

## One Application, Several Windows

CoCoVM uses `eframe`, the native application shell around the immediate-mode GUI library `egui`. In a retained-mode toolkit, the program constructs a tree of buttons, menus, and views, then mutates those objects later. In immediate mode, it describes the visible interface again on every update: draw this toolbar, show this menu if it is open, reserve the remaining rectangle for the display. `egui` retains the interaction state it needs, but application code remains ordinary control flow rather than a long-lived widget hierarchy.

There is one root `ManagerApp`. It owns each running `CocoApp`, and each `CocoApp` owns a `coco-core` `Machine` plus host-only state: its texture, audio output, input queues, scheduling clock, menus, and status lights. Production does not launch a separate `eframe` application for every VM. The manager calls each VM's `window_ui` method while it draws the root application.

On a native backend, each running VM appears in an *immediate viewport*: an operating-system window whose contents are drawn from the root update. A runtime session identifier, rather than the editable machine name, keys the viewport. Renaming a machine therefore changes its title without creating a new window. The VM window reads its own focus and minimized state, because the manager window may be focused while a VM is in the background.

```rust,ignore
fn native_vm_window(
    ctx: &egui::Context,
    vm: &mut crate::CocoApp,
    viewport_id: egui::ViewportId,
    builder: egui::ViewportBuilder,
) -> bool {
    ctx.show_viewport_immediate(viewport_id, builder, |ui, _class| {
        let repaint_delay = crate::app::scheduling::background_delay(ui.ctx());
        vm.window_ui(ui, repaint_delay);
        let close_requested = ui.ctx().input(|i| i.viewport().close_requested());
        if close_requested {
            ui.ctx()
                .send_viewport_cmd(egui::ViewportCommand::CancelClose);
        }
        close_requested
    })
}
```
*Listing 20-1. A running VM is drawn in an immediate viewport and reports an OS close request to the manager (crates/coco-egui/src/manager/vm_windows.rs, lines 32–48).*

Canceling the native close is deliberate. Closing a running VM may require a choice about shutting down or suspending, so the manager—not the window system—owns the lifecycle transition. Chapter 21, *The Virtual Machine Manager*, follows that transition and the files it touches.

Some backends cannot create native child windows. CoCoVM then falls back to a small `egui::Window` over the manager. It shows the bare display rather than duplicating chrome that does not fit comfortably inside the manager canvas. The fallback still calls the same emulation step, so it changes presentation, not the virtual machine's timing model.

## What One Host Frame Does

In this chapter, *field* means one vertical pass of the emulated video beam. A *frame* is one update of the desktop interface. They are related only by time. A host frame may run no emulated fields, one field, or several fields. That distinction is the foundation of the frontend.

The VM update does its time-sensitive work before drawing any chrome. It services DriveWire, consumes keyboard events, applies joystick state, advances the machine, drains its audio, uploads a framebuffer texture when presentation is due, and requests the next service. The toolbar, menus, dialogs, status bar, and central display panel are drawn afterward.

![One frontend frame carries input through field execution to audio, texture presentation, chrome, and the next absolute deadline.](images/fig-20-01-frame-loop.svg)
*Figure 20-1. One frontend frame carries input through field execution to audio, texture presentation, chrome, and the next absolute deadline.*

```rust,ignore
pub(crate) fn step_emulation(&mut self, ctx: &egui::Context, repaint_delay: Option<Duration>) {
    self.poll_drivewire_host();
    self.handle_input(ctx);
    self.drive_joysticks(ctx);

    let fast_forwarding = self.running && self.is_fast_forwarding();
    if self.running {
        if fast_forwarding {
            self.run_fast_forward_slice();
        } else {
            let cushion = repaint_delay.unwrap_or_else(|| {
                scheduling::foreground_cushion(self.machine.config.video.field_rate_hz())
            });
            self.run_emulation_fields(Some(cushion));
        }
        // ...
        self.emit_audio(fast_forwarding);
    }
    if !self.running {
        // Includes breakpoints hit above, even if no paused repaint follows.
        self.reset_emulation_clock();
    }
    self.poll_drivewire_host();

    self.upload_framebuffer_texture(ctx);
    if self.running {
        self.schedule_next_service(ctx, repaint_delay);
    }
}
```
*Listing 20-2. Input, emulation, audio, presentation, and scheduling form one VM update (crates/coco-egui/src/app/frame.rs, lines 150–184, excerpted).*

The second DriveWire poll is not redundant. The fields just executed may have completed a guest request, and the host side can observe it before the UI callback returns. Likewise, input is applied before fields run, so the next emulated scan sees the current host state rather than state delayed by another desktop frame.

Texture upload is also scheduled work rather than an unconditional copy. A running machine considers presentation at its service cadence; the presentation cache avoids converting unchanged pixels or unchanged display settings. A paused or suspended machine with a static display requests no periodic repaint. Television noise is different because it is intentionally animated: when the machine is not running, the frontend uses a 60 Hz foreground presentation timer or the 100 ms background timer. A running TV shares the VM's service ticks instead of adding a competing 60 Hz wakeup beside the machine's slightly different field rate.

The design keeps emulation on the UI thread. That avoids locks around every machine operation and makes the order between input, control requests, emulation, and rendering explicit. The cost is equally explicit: a long field loop blocks the manager. The bounded real-time catch-up and sliced fast-forward paths are the two mechanisms that keep that cost finite.

## Owing Fields to the Wall Clock

Each VM carries a floating-point `field_debt`. At a field rate of about 60 Hz, 8 ms of host time earns roughly 0.48 field. Nothing runs yet; the fraction remains. Another 9 ms raises the total above one, so the frontend runs one field and carries the remainder forward. On a 120 Hz monitor, every other host frame commonly runs no field. On a 30 Hz display, an update commonly runs two. In both cases the guest follows elapsed time rather than monitor refresh.

The first update after a start or clock reset earns no time. There is no previous instant from which to measure a meaningful interval. Later updates replace `last_update`, clamp the elapsed duration, add `elapsed × field_rate` to the debt, and withdraw its integer part.

```rust,ignore
fn fields_due_at(&mut self, now: std::time::Instant) -> usize {
    let elapsed = self
        .last_update
        .replace(now)
        .map_or(std::time::Duration::ZERO, |prev| now - prev);
    let clamped = elapsed.min(std::time::Duration::from_secs_f64(MAX_FRAME_DT));
    self.total_runtime += clamped;
    let dt = clamped.as_secs_f64();
    self.field_debt += dt * self.machine.config.video.field_rate_hz();
    let due = (self.field_debt as usize).min(MAX_FIELDS_PER_UPDATE);
    self.field_debt = (self.field_debt - due as f64).min(1.0);
    due
}
```
*Listing 20-3. Fractional field debt decouples guest speed from host redraw frequency and bounds catch-up work (crates/coco-egui/src/app/frame.rs, lines 130–142).*

Two limits turn a host stall into dropped time rather than a catch-up spiral. `MAX_FRAME_DT` credits at most 0.25 seconds, even if the process was hidden or stopped in a debugger for much longer. `MAX_FIELDS_PER_UPDATE` then runs at most eight fields in one UI update. After subtracting those fields, the remaining debt is capped at one field. A 500 ms stall therefore does not produce a half-second burst. The VM makes bounded progress, discards the excess, and resumes from near the current wall clock.

![Fractional debt accumulates normally, but a long host stall is clamped and only eight fields are run before excess debt is dropped.](images/fig-20-02-field-debt.svg)
*Figure 20-2. Fractional debt accumulates normally, but a long host stall is clamped and only eight fields are run before excess debt is dropped.*

That policy prefers responsiveness and usable audio over preserving every lost millisecond. It does not promise that the guest maintains real time through arbitrary host stalls. A heavily overloaded host can still make the VM late. The important property is recovery: lateness cannot demand unlimited work from the next UI callback.

`total_runtime` uses the same clamped duration during ordinary pacing. Fast-forward accounts for runtime differently, using the number of emulated fields divided by the configured field rate. Thus the manager's runtime statistic describes virtual powered-on time without pretending that an unthrottled run lasted as long on the host as it did for the guest.

## Deadlines, Focus, and the Audio Cushion

Field debt answers how much emulation to run when the frontend wakes. It does not decide when to wake. For that, each VM has service and presentation deadlines derived from an absolute process-wide epoch.

A relative timer that says “wake one field from now” after every incidental update drifts. Mouse motion or a manager repaint may arrive early; if the timer is restarted from that event, the next real field moves later. CoCoVM instead aligns deadlines to multiples of the requested interval since a shared epoch. An early update leaves an unexpired deadline unchanged. A late update skips expired boundaries and chooses the next future boundary.

```rust,ignore
fn advance(
    timer: &mut Option<(Instant, Duration)>,
    epoch: Instant,
    now: Instant,
    interval: Duration,
) -> bool {
    if let Some((deadline, previous_interval)) = *timer
        && interval == previous_interval
        && now < deadline
    {
        return false;
    }
    let elapsed = now.saturating_duration_since(epoch).as_nanos();
    let remainder = Duration::from_nanos((elapsed % interval.as_nanos()) as u64);
    *timer = Some((now + interval - remainder, interval));
    true
}
```
*Listing 20-4. A timer advances to the next interval boundary measured from the shared epoch (crates/coco-egui/src/app/scheduling.rs, lines 95–111).*

Sharing the epoch matters when several VM windows have the same cadence. If they opened at unrelated times and each kept its own phase, one could wake the root application just after another had gone idle. Aligned deadlines let equal-cadence VMs request the same host wake. Background service intervals remain whole multiples of a field, so they can align with foreground work too.

![Two VM windows opened at different times share epoch-aligned service deadlines; early UI events do not move those deadlines.](images/fig-20-03-aligned-deadlines.svg)
*Figure 20-3. Two VM windows opened at different times share epoch-aligned service deadlines; early UI events do not move those deadlines.*

The policy comes from each VM viewport. A viewport known to be unfocused or minimized uses the background interval of 100 ms. An unknown focus state stays at foreground cadence. `egui` does not expose general occlusion here, so a window covered by another window is not necessarily recognized as background. This is a conservative fallback: run too often when visibility is unknown rather than silently reduce service for a window that may be visible.

The requested deadline is not a reservation. An input event can wake the UI early, and native event delivery, drawing, or buffer swapping can deliver it late. Audio makes such lateness audible, so scheduling and audio share a small amount of state.

In the foreground, the VM runs two fields ahead when it enters real-time service. In the background, it targets enough buffered audio to span the 100 ms delay. The desired cushion is the ceiling of `delay × field_rate`, bounded so that the cushion plus the eight-field catch-up limit still fits inside the 250 ms audio ring. At the configured rates this gives six cushion fields and a five-field service interval for NTSC, or four cushion fields and a three-field interval for PAL. Service occurs one field before the cushion would run out.

Entering a larger cushion runs only the additional fields. Leaving it does not run the machine backward. Instead, the frontend subtracts those ahead-of-time fields from `field_debt`; the VM idles while wall time catches up. The audio already in the ring continues playing during that pause. Only completed fields count toward the cushion, so a breakpoint reached while filling it does not claim audio that was never produced.

```rust,ignore
fn adjust_audio_cushion(&mut self, repaint_delay: Option<Duration>) {
    let desired = repaint_delay.map_or(0, |delay| {
        scheduling::cushion_fields(self.machine.config.video.field_rate_hz(), delay)
    });
    if desired > self.audio_cushion_fields {
        let before = self.fields_run;
        self.run_fields(desired - self.audio_cushion_fields);
        self.audio_cushion_fields += (self.fields_run - before) as usize;
    } else if desired < self.audio_cushion_fields {
        self.field_debt -= (self.audio_cushion_fields - desired) as f64;
        self.audio_cushion_fields = desired;
    }
}
```
*Listing 20-5. Increasing the audio cushion runs ahead; reducing it pays those fields back through clock debt (crates/coco-egui/src/app/frame.rs, lines 49–61).*

Pause, reset, restore, and the end of fast-forward clear the relevant scheduling or audio accounting. Without that reset, time spent in a debugger or state-loading dialog would appear as guest debt, and the next update would try to catch up with time during which the VM was intentionally stopped.

## Fast-Forward Without Freezing the Manager

The MCP `wait` and `wait_for_text` operations sometimes care about a guest condition rather than real time. Waiting ten emulated seconds need not consume ten host seconds. CoCoVM can run the target VM unthrottled until it reaches a field count, matches screen text, hits a breakpoint, or exhausts the request's limit.

An unbounded loop on the UI thread would make that speed useless. The manager would stop drawing, other VMs would stop advancing, and the operating system could mark the application unresponsive. CoCoVM therefore gives each UI update a 50 ms fast-forward slice. It runs fields one at a time until the slice deadline or stop condition, returns to `egui`, requests an immediate repaint, and continues in the next update. The manager and peer VMs regain control several times per second.

Fast-forward bypasses wall-clock debt and the audio cushion. Each slice drains the audio generated by the core but discards it instead of filling the host ring at an impossible rate. The output fades toward silence as it does for any underrun. When the run ends, `reset_emulation_clock` clears the old timestamp, debt, cushion, and service deadline. The next real-time update starts from zero rather than owing the host duration spent fast-forwarding.

Screen matching is checked after each field, not once per slice. The reply therefore describes the screen that satisfied the request rather than a later screen reached by another 50 ms of guest execution. A plain field wait avoids the decoding cost because it has no text matcher to test.

Only one fast-forward may be active for a VM. Two concurrent requests could disagree about the stopping point and about when real-time pacing resumes. A paused VM also refuses to start one. These are control semantics, but they protect the clock model from ambiguous ownership.

## From Host Input to CoCo Pins

The frontend's input problem is not “send characters to BASIC.” The CoCo has a keyboard matrix and analog joystick potentiometers. Games scan physical positions, distinguish shifted keys, and measure charging time. The host paths must end in those devices, which [Chapter 9](ch09-the-pias.md) describes from the hardware side.

![Application hotkeys are consumed before keyboard events reach positional or symbolic input, while mouse, gamepad, keys, and remote control converge on joystick pots and buttons.](images/fig-20-04-input-paths.svg)
*Figure 20-4. Application hotkeys are consumed before keyboard events reach positional or symbolic input, while mouse, gamepad, keys, and remote control converge on joystick pots and buttons.*

Keyboard input begins with ownership. On a focus-loss frame, the backend may omit release events. CoCoVM therefore releases the host-driven matrix, clears local type-ahead, and resets remembered modifiers whenever the VM lacks reliable keyboard focus. A text field, focused button, or machine-type prompt likewise owns the keyboard and releases the matrix. This prevents a key held while a dialog opens from sticking in the guest.

Application hotkeys are consumed before the code snapshots the remaining events. The key-layout toggle, keyboard-mode switch, quick save and load chords, and optional debugger shortcut therefore never become CoCo keypresses. The **New Machine** chord is deliberately consumed as a no-op in a VM window: it belongs to the application, not the emulated matrix.

```rust,ignore
/// Shortcuts that open UI rather than reaching the machine. Consumed before
/// `handle_input`'s event snapshot, so the keypress never reaches the CoCo matrix,
/// and before its text-widget gate, so they stay live while a text field has focus.
pub(crate) fn consume_app_shortcuts(&mut self, ctx: &egui::Context) {
    let hotkeys = self.hotkeys;
    // Consumed here as a deliberate no-op, so it doesn't type into the machine.
    let _ = ctx.input_mut(|i| hotkeys.new_machine.consume(i));
    if ctx.input_mut(|i| hotkeys.key_layout.consume(i)) {
        self.show_kbd_help = !self.show_kbd_help;
    }
    if ctx.input_mut(|i| hotkeys.keyboard_mode.consume(i)) {
        self.set_mode(match self.kb_mode {
            KbMode::Positional => KbMode::Symbolic,
            KbMode::Symbolic => KbMode::Positional,
        });
    }
    // ...
}
```
*Listing 20-6. Frontend shortcuts are removed before keyboard events can drive the emulated matrix (crates/coco-egui/src/app/input.rs, lines 95–127, excerpted).*

Positional mode maps physical host keys to matrix positions and writes press and release state directly. Symbolic mode turns text events into queued taps; paste uses the same queue in either mode. The type-ahead state machine holds each synthesized key for at least two fields and releases it for at least one, advancing as emulated fields run rather than as desktop frames draw. While local or remote type-ahead is active, it owns the matrix so a positional snapshot cannot overwrite a key midway through its hold.

Remote typing has a separate queue and hold state. Host focus loss clears local held keys and paste because those depend on a focused desktop window, but it deliberately does not cancel an MCP driver's session. Remote input progresses from the field loop and remains meaningful when no human is focused on the viewport.

Joysticks have four selectable sources per port: none, mouse, gamepad, or keys. With no source, the frontend recenters both pots and releases both buttons so a disconnected source cannot leave a direction held. Arrow keys drive axes and Z/X drive buttons in key mode; those keys are then withheld from keyboard-matrix handling.

Mouse axes are normalized over the active picture, not the entire framebuffer including border. A pointer in the border can still drive the stick, clamped to full deflection, while a pointer outside the display leaves the last pot position unchanged. Fire buttons latch only when the press begins on the display's own `egui` layer. Clicking a menu floating over the picture cannot fire the guest's joystick merely because its coordinates fall inside the display rectangle.

The process owns one `gilrs` gamepad backend. Every VM receives a cloneable `Rc<RefCell<...>>` handle to its retained state. The first poll drains the host event queue; later VMs in the same UI pass read the same snapshot instead of opening their own device handles or missing events already consumed by a peer. The manager services that backend at least every 100 ms even when every VM is stopped or its window is closed.

Remote joystick control is applied last, after the selected host source, so an automation client has an explicit override. All paths end by setting the same core axes and buttons. The guest sees PIA behavior, not whether the value originated in a mouse, a gamepad, or an MCP request.

## Chrome That Reports Hardware Activity

The VM window surrounds the 4:3 display with a toolbar, menus, dialogs, and a status bar. The toolbar provides lifecycle and common media actions. Menus expose devices whose options are too large for a single button. The status bar shows the current display, sound, keyboard, joysticks, and attached media. The manager can select icon-only modes independently for the toolbar and status bar, trading labels for display area without changing any machine state.

`TODO(screenshot): Capture a running CoCoVM VM window at default size with the full toolbar and labeled status bar visible, and open the Disks menu so its mounted-drive actions can be read.`

*Figure 20-5. A VM window with its toolbar, status bar, and Disks menu open.*

The device icons are painted vectors rather than font glyphs or image files. This keeps their geometry and active color consistent across platforms. Idle devices use dark gray; active devices use red. A tape reel advances from tape position or motor time, while storage and communication devices expose monotonic counters such as sectors or bytes transferred.

A counter change is instantaneous, so drawing it for only one host update would produce an easy-to-miss flicker. `ActivityLatch` stretches a change into a 200 ms pulse. Its first observation merely records the current value. That rule matters after loading a state: a restored counter of 40,000 does not falsely claim that 40,000 bytes just moved. Later changes in either direction light the icon, because loading an older state can legitimately make a counter decrease.

```rust,ignore
impl ActivityLatch {
    /// Observe the current value of the counter this latch is tracking,
    /// returning whether the icon should draw active (see the type doc for the rules).
    pub(crate) fn observe(&mut self, count: u64) -> bool {
        self.observe_at(count, std::time::Instant::now())
    }

    /// [`Self::observe`] with an injected clock reading, so tests can
    /// control time directly instead of sleeping.
    fn observe_at(&mut self, count: u64, now: std::time::Instant) -> bool {
        match self.last {
            None => {
                // First-ever observation: prime only, never light.
                self.last = Some(count);
            }
            Some(last) if last != count => {
                self.last = Some(count);
                self.last_change = Some(now);
            }
            _ => {}
        }
        self.last_change
            .is_some_and(|t| now.duration_since(t) < ACTIVITY_HOLD)
    }
}
```
*Listing 20-7. An activity latch turns a counter transition into a visible, clock-bounded pulse (crates/coco-egui/src/status_icons.rs, lines 104–128).*

Expiration is lazy. The latch does not schedule a repaint at the exact end of 200 ms; the next draw compares the stored instant with the wall clock. A window that has not redrawn for a second returns directly to idle instead of showing one stale active frame. The UI indication is deliberately host state and is not serialized with the virtual machine.

## Measuring the Scheduler

Scheduling changes need two kinds of evidence. Deterministic tests inject instants and viewport state to check the rules: absolute deadline advancement, early incidental repaints, focus and minimized transitions, unknown focus, mixed intervals, pause and resume, bounded host stalls, audio capacity, and cushion payback. Input tests check focus loss, shortcut consumption, keyboard ownership, pointer mapping, mouse-button gating, and shared gamepad state. Activity-latch tests inject time rather than sleeping.

Native measurement answers a different question: whether those rules reduce work on a real desktop while the guest keeps advancing. The published scheduling comparison uses three fresh-process captures per revision and workload, each with a three-second warmup and a ten-second measurement window. In its manager-focused BASIC/RGB fixture, median process CPU changes from 19.71% to 4.21%, manager UI callbacks from 89.69 to 13.18 per second, and guest cadence from 59.97 to 59.98 fields per second. Four BASIC/RGB VMs change from 34.08% to 11.19% while retaining 239.56 aggregate fields per second after the change.

Those numbers describe the measured fixtures, not a promise that every machine uses 4% CPU. Default-TV presentation costs more than RGB, active cartridges and audio devices add work, and host hardware differs. The results also do not measure physical monitor presents, GPU submissions, or input-to-photon latency. Application callback and texture-upload counts are proxies for frontend work. Native automation could not establish a minimized-window transition, so deterministic tests provide that coverage.

Chapter 26, *Performance*, returns to the measurement harnesses, their before-and-after results, and the work they cannot measure.

Audio results deserve the same restraint. The captures report fewer missing frames in several workloads and no overflow frames, but missing-frame counts vary between repetitions. The cushion is protection against ordinary callback jitter, not a guarantee against every host stall. That qualification matches the implementation: field debt is bounded precisely because the frontend chooses recovery over an impossible attempt to replay all lost time.

## Two Clocks, One Convincing Machine

The desktop frame and the emulated field now have separate jobs. `egui` decides when the application may respond and draw. Field debt decides how much guest time has elapsed. Absolute deadlines keep service from drifting with incidental UI events, while a shared epoch lets multiple machines wake together. Audio runs slightly ahead to survive normal lateness and pays that lead back when policy changes. Fast-forward borrows the same UI thread in short slices and resets the real-time clock when it finishes.

Input follows the same boundary. Host keys, pointer coordinates, gamepad events, and remote requests are frontend concerns, but they converge on the keyboard matrix and joystick pots the machine actually exposes. Chrome observes counters and state without becoming part of the snapshot. The result is not a guest bolted to a window refresh; it is a timed machine whose desktop presentation can speed up, slow down, lose focus, or move between monitors without redefining a field.

Chapter 21 widens the view from one running window to the manager that creates, suspends, resumes, configures, and ultimately owns every one of them.
