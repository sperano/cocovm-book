# Driving the Machine from Outside: The MCP Server

The green `OK` prompt is an invitation to a person: put your hands on the
keyboard and tell the computer what to do. It is a poor interface for a test
runner. A runner can synthesize keys, but it also needs to know when the ROM has
noticed them, whether the screen contains the expected answer, and which of
several open machines received the input. An AI agent has the same problem. A
picture of a CoCo is useful to it; a named operation such as “type this line and
wait for BASIC to answer” is better.

CoCoVM puts that interface inside the desktop application. Its Model Context
Protocol (MCP) endpoint can enumerate saved machines, start one, attach media,
type at the keyboard, inspect the display, read memory, and operate the
debugger. The protocol does not bypass the emulator's ordinary ownership
rules. A disk is still inserted by the application, a key still passes through
the emulated keyboard, and a deferred request completes only after the frame
loop observes the requested condition.

This chapter follows one request from an HTTP socket to the VM and back. Along
the way, we will see why the network threads never touch a `CocoApp`, why the
frame loop does not wait for a client, and how a high-level tool such as
`enter_basic` is assembled from the same low-level calls exposed to clients.
The result is not merely a remote-control socket. It is a bounded,
machine-readable version of the application's own controls.

## A Protocol Instead of a Bag of Shortcuts

Remote control could have begun as a private TCP command: one byte to reset,
another to press a key. That design becomes awkward as soon as a client needs
discovery, typed arguments, errors, images, or a way to say which VM it means.
MCP supplies those conventions. JSON-RPC supplies request identifiers and
method dispatch. Streamable HTTP supplies a transport that existing MCP
clients already know how to configure.

The endpoint is useful to three kinds of caller. Automation can boot a saved
machine and collect a screen without learning the desktop UI. Tests can drive
the same boundary a human-facing client uses. An agent can discover operations
through `tools/list`, call them with JSON arguments, and attach the current
screen as a resource. All three benefit from errors that describe the current
state: “call `start_vm` first” is more useful than a failed write to a closed
window.

There is also a boundary worth preserving. The MCP code does not become a
second emulator frontend with its own disks, breakpoints, or pause state. It
uses the manager's saved-machine slugs, the application's media methods, and
the debugger state introduced in [Chapter 23](ch23-the-debugger.md). A
breakpoint set from the debugger window is therefore visible through MCP, and
a breakpoint set remotely appears in the window. One machine has one state,
however many surfaces control it.

![HTTP carries JSON-RPC messages; MCP turns them into tools and resources; the control backend crosses into the manager and VM.](images/fig-24-01-layers.svg)
*Figure 24-1. The protocol layers keep wire parsing separate from machine control.*

Figure 24-1 is deliberately layered. The bottom of the stack owns the machine,
while the top owns bytes arriving from a client. Between them, MCP names an
operation and the backend translates it to CoCoVM's internal `Request` and
`Reply` types. The same MCP method handler can consequently be tested with a
mock backend, without a socket, an egui context, or an MC6809.

### What the Transport Promises

CoCoVM implements the JSON-response portion of MCP's streamable HTTP
transport. It accepts HTTP/1.1 requests at `/mcp`, keeps a connection alive for
more than one request, and returns ordinary JSON bodies. It does not implement
Server-Sent Events, chunked request bodies, resource subscriptions, or
server-to-client list-change notifications. A `GET /mcp` receives “no SSE
stream offered”; client work travels in `POST` requests. `DELETE /mcp` removes
the named MCP session.

The HTTP implementation is intentionally small. Request headers may occupy at
most 16 KiB and a body at most 1 MiB. Reads and writes have a 30-second I/O
timeout. The server accepts at most 32 simultaneous sockets, holds no more than
64 sessions, and gives the frame loop a queue of 16 calls. A full connection
set receives HTTP 503 before a worker thread is created; a full call queue
becomes an MCP tool error. These are separate limits because a quiet keep-alive
connection costs something different from a request waiting for the UI
thread.

One accept thread owns the listener. Each admitted connection gets a worker
thread that parses HTTP, authenticates the request, dispatches JSON-RPC, and
waits for any call that must cross into the application. `initialize`, `ping`,
`tools/list`, and lifecycle notifications can be answered on that worker.
`tools/call` and `resources/read` eventually use the backend and may wait for
the frame loop. This division keeps wire work away from egui while avoiding a
network poll inside every rendered frame.

MCP sessions outlive individual TCP connections. `initialize` negotiates a
protocol version and creates a 32-hex-digit session identifier. Later requests
carry it in `Mcp-Session-Id`; a missing identifier receives HTTP 400 and an
unknown or expired one receives 404, telling the client to initialize again.
An idle session expires after five minutes. Its in-flight count prevents a
long operation—an 8,192-character BASIC listing can take minutes—from expiring
while its response is still being produced.

CoCoVM speaks three dated protocol versions. The differences are narrow and
explicit:

| Negotiated version | Batches | Tool annotations | Structured tool output | Resource titles |
| --- | --- | --- | --- | --- |
| `2024-11-05` | No | No | No | No |
| `2025-03-26` | Yes | Yes | No | No |
| `2025-06-18` | No | Yes | Yes | Yes |

The batch column is easy to misread: batching belongs specifically to the
March 2025 version, not to every later date. For non-initialization requests,
an `MCP-Protocol-Version` header can select any supported version for that
request; otherwise the session's negotiated version applies. An unsupported
header is an HTTP 400 rather than a silent downgrade.

```rust,ignore
pub(crate) fn parse(version: &str) -> Option<Self> {
    match version {
        PROTOCOL_VERSION_2024_11_05 => Some(Self::November2024),
        PROTOCOL_VERSION_2025_03_26 => Some(Self::March2025),
        PROTOCOL_VERSION_2025_06_18 => Some(Self::June2025),
        _ => None,
    }
}

// ...

pub(crate) fn accepts_batches(self) -> bool {
    self == Self::March2025
}

// ...

fn supports_structured_output(self) -> bool {
    self == Self::June2025
}
```
*Listing 24-1. Version-dependent MCP features are explicit predicates (crates/coco-egui/src/control/mcp.rs, lines 35–42 and 52–64, excerpted).*

The MCP layer uses those predicates to remove fields older clients do not
understand. June 2025 clients receive an `outputSchema` in applicable tool
definitions and matching `structuredContent` in results. Older clients still
receive the human-readable text content. Compatibility is therefore a matter
of shaping the response, not maintaining three implementations of every tool.

### The Local Port Is Still a Security Boundary

By default the listener binds `127.0.0.1:6809`. That prevents another computer
from opening a connection, but it does not make the endpoint private from
software already running on the same host. An MCP caller can poke memory and
mount host files. If that authority needs a credential, `control_token`,
`COCOVM_CONTROL_TOKEN`, or `--control-token` supplies a bearer token. The
configuration file or environment is preferable to a command-line flag,
because other local users may be able to read the process list.

The configured token is trimmed and immediately hashed with SHA-256. CoCoVM
stores the fixed-size digest rather than the token. For each request it hashes
the presented bearer credential and compares every digest byte, accumulating
all differences before deciding. That comparison does not reveal a matching
prefix or token length through early-return timing. The `Debug` implementation
prints only `BearerToken(..)`, so a diagnostic dump does not expose even the
digest for offline guessing.

```rust,ignore
pub fn authorizes(&self, authorization: Option<&str>) -> bool {
    let Some(credentials) = authorization.and_then(bearer_credentials) else {
        return false;
    };
    constant_time_eq(&self.digest, &digest(credentials.as_bytes()))
}

// ...

fn constant_time_eq(a: &[u8; DIGEST_LEN], b: &[u8; DIGEST_LEN]) -> bool {
    let diff = a.iter().zip(b).fold(0_u8, |acc, (x, y)| acc | (x ^ y));
    std::hint::black_box(diff) == 0
}
```
*Listing 24-2. Authentication compares fixed-size token digests without an early exit (crates/coco-egui/src/control/auth.rs, lines 38–44 and 68–71).*

Authentication happens after the request headers arrive but before the body is
read. A bad credential therefore cannot occupy a connection slot while slowly
sending a body as large as the normal request limit. The reply is HTTP 401,
includes a `WWW-Authenticate: Bearer realm="cocovm"` challenge, and closes the
connection.

Loopback has a second, less obvious threat. A hostile web page can use DNS
rebinding to make a browser's `fetch` appear to target a service on the local
machine. Browsers identify the page's origin, so CoCoVM rejects any `Origin`
whose host is not `localhost`, `127.0.0.1`, or `[::1]`. A non-browser MCP
client normally sends no `Origin` and is admitted. This check protects a
loopback endpoint from browser context; it is not a substitute for a bearer
token when other local processes are untrusted.

`control_bind_all` asks CoCoVM to bind `0.0.0.0`, but the request is honored
only when a token exists. Without one, the application logs a warning and
continues on loopback. Even with a token, the transport remains plain HTTP.
The README therefore limits all-interface use to a trusted network or an SSH
tunnel. The token authenticates; it does not encrypt.

## The Catalog Is the User Interface

An MCP client learns the server through `initialize`, `tools/list`, and
`resources/list`. Tool definitions carry JSON Schemas, descriptions, and—on
newer protocol versions—behavior annotations and output schemas. Those
descriptions matter because an agent chooses calls from them. A precise bound
such as “up to 4,096 bytes” is part of the interface, not a comment hidden in
the implementation.

The tools fall into a few working groups:

- Lifecycle tools—`list_vms`, `start_vm`, `stop_vm`, and `suspend_vm`—work
  with the manager's saved machines. `list_vms` reports status, model, RAM,
  CPU, cartridge, and mounted media.
- Observation tools—`screen_text`, `screenshot`, and `read_printer`—return
  decoded text, a PNG, or accumulated printer output.
- Input and time tools—`type_text`, `enter_basic`, `press_keys`, `joystick`,
  `reset`, `set_running`, `wait`, and `wait_for_text`—act like controls a
  person could operate, with explicit completion conditions.
- Memory and program tools—`peek`, `poke`, and `load_binary`—use the current
  CPU mapping by default; `peek` and `poke` can instead address installed
  physical RAM.
- Media tools insert and eject floppies, tapes, VHDs, and DriveWire disks;
  rewind tape; insert or remove a cartridge; and select a Multi-Pak slot.
- State tools—`save_state` and `load_state`—use a path or a numbered quick
  state, joining the snapshot machinery from [Chapter 22](ch22-save-states.md).
- Debugger tools read and write registers, step, disassemble, manage
  breakpoints and watchpoints, run until a stop, and control the trace ring.

Most tools accept an optional `vm` slug. Omitting it means “the only running
VM,” not “whichever window happens to have focus.” With none running, the
error asks for a slug. With several, the error lists their slugs and again asks
the caller to choose. A named read-only operation can inspect a suspended VM
whose window remains alive; a mutation generally requires the machine to be
running. Centralizing this rule in `resolve_vm` prevents tools from developing
slightly different ideas about the current machine.

Several bounds protect both the application and the client from accidental
large work. One `peek` or `poke` covers at most 4,096 bytes. A watchpoint range
covers at most 4,096 addresses. A step call executes at most 10,000 CPU units,
and disassembly returns at most 256 instructions. A wait lasts at most 3,600
fields—about one minute at 60 Hz. These limits are also expressed in schemas,
so a client can reject an invalid call before sending it.

Structured output keeps a useful dual interface. For example, `screen_text`
returns a fenced display and cursor description for a person or language
model. Under the June 2025 protocol it also returns line strings, the video
mode, and an optional row and column under `structuredContent`. Code can use
the JSON without scraping the prose, while an older client still has
something readable.

### Screens as Resources

Tools answer questions; resources provide attachable content. For every saved
VM, `resources/list` advertises two URIs:

```text
cocovm://vm/<slug>/screen.txt
cocovm://vm/<slug>/screen.png
```

The text resource is the decoded text display: normally 32 columns by 16 rows,
or 40/80 columns in a CoCo 3 high-resolution text mode. A graphics screen
becomes a one-line note rather than invented characters. The PNG resource is
the framebuffer stretched to the display's default 4:3 shape. A client can
attach either resource to a prompt without first deciding which screen tool
to call.

`resources/templates/list` publishes the same two URI patterns with `{slug}`
as the template variable. `resources/read` translates the chosen URI into the
same internal `ScreenText` or `Screenshot` action used by tools. Unknown URI
shapes and unknown VM slugs receive MCP's resource-not-found error. A known VM
that is powered off instead receives the manager's operational error. This
distinction lets a client correct a typo differently from a stopped machine.

There are no resource subscriptions. A changed screen would require a
server-to-client stream, and this transport deliberately offers JSON responses
only. A client reads again when it needs a fresh view.

## Crossing into the Frame Loop

Network threads cannot safely borrow egui's `ManagerApp`, and the UI thread
must not block on a socket. CoCoVM joins the two worlds with a bounded channel.
The connection worker turns a tool call into an internal `Request`, pairs it
with a one-shot reply channel, and uses `try_send` to enqueue an `Incoming`.
It then requests an egui repaint and waits on its own reply receiver. The UI
thread will see the call on its next manager update.

![A connection worker queues an Incoming request; the manager drains it, acts on the VM, and returns a Reply through the waiting handle.](images/fig-24-02-tool-call-path.svg)
*Figure 24-2. A tool call crosses threads as owned data and returns on a one-shot channel.*

`Incoming` owns both the request and its `ReplyHandle`. Splitting it transfers
the request into dispatch while retaining exactly one way to answer. An
immediate action consumes the handle in the same update. A deferred action
moves it into `PendingControl`, perhaps for many fields. No borrowed VM state
crosses the thread boundary.

```rust,ignore
pub struct Incoming {
    pub request: Request,
    reply: ReplyHandle,
}

// ...

pub fn into_parts(self) -> (Request, ReplyHandle) {
    (self.request, self.reply)
}

// ...

pub struct ReplyHandle {
    tx: mpsc::Sender<Response>,
    abandoned: Arc<AtomicBool>,
}

// ...

pub fn reply(self, response: Response) {
    let _ = self.tx.send(response);
}

// ...

pub(crate) fn is_abandoned(&self) -> bool {
    self.abandoned.load(Ordering::Acquire)
}
```
*Listing 24-3. An incoming call carries owned work, one reply path, and a shared abandonment flag (crates/coco-egui/src/control.rs, lines 117–123, 144–153, and 167–175, excerpted).*

The manager drains at most eight queued calls per `update`. A bounded drain
prevents a busy client from monopolizing the UI update that must also run
machines and draw windows. If it consumes the full budget, it requests another
repaint so the remaining queue is not stranded. A wake gate coalesces repeated
network wakeups into one repaint request until dispatch begins.

Dispatch divides operations into *immediate* and *deferred* actions. Reading a
screen, poking memory, inserting a disk, or changing a breakpoint can finish
during the current update and send a reply at once. Typing text cannot: the
emulated keyboard scanner needs fields in which to observe key presses and
releases. `wait`, `wait_for_text`, held keys, and `run_until_break` likewise
have completion conditions in emulated time.

The common `start_deferred` path first removes abandoned work and enforces a
second capacity of 16 pending operations. It resolves a running VM, starts the
operation, and stores the returned condition with an expected field count and
a deadline. The pending request names its target by slug rather than vector
index, because manager entries can be inserted, removed, renamed, or sorted
while the request waits.

```rust,ignore
fn start_deferred(
    &mut self,
    reply: ReplyHandle,
    vm: Option<String>,
    fast_forward: bool,
    start: impl FnOnce(&mut CocoApp) -> Result<(PendingCondition, u64), String>,
) {
    if reply.is_abandoned() {
        return;
    }
    self.prune_abandoned_pending();
    if self.pending.len() >= super::MAX_PENDING_CONTROL_REQUESTS {
        return reply.reply(Response::Err(super::CONTROL_PENDING_OVERLOADED.into()));
    }
    let idx = match self.resolve_vm(&vm, true) {
        Ok(idx) => idx,
        Err(e) => return reply.reply(Response::Err(e.into())),
    };
    let slug = self.entries[idx].slug.clone();
    let app = self.vm_mut(idx);
    let field_rate_hz = app.machine.config.video.field_rate_hz();
    match start(app) {
        Ok((condition, expected_fields)) => {
            let pending =
                PendingControl::new(reply, slug, condition, expected_fields, field_rate_hz);
            self.pending.push(if fast_forward {
                pending.with_fast_forward()
            } else {
                pending
            });
        }
        Err(e) => reply.reply(Response::Err(e.into())),
    }
}
```
*Listing 24-4. Deferred work starts on the UI thread and leaves behind a condition, not a blocked frame (crates/coco-egui/src/manager/control/dispatch.rs, lines 399–437).*

The manager checks pending conditions after running the VMs' fields. This
ordering is important: a request waiting for the next field can complete in
the update that actually advanced it, and screen matching sees the display
produced by that work. Each check yields one of six outcomes: done, target
gone, target paused, timed out, still waiting, or typing progressed. Progress
extends the typing deadline because a busy target may drain queued taps more
slowly than their nominal pace.

![A deferred request starts in Waiting, remains there or records Progress, and finishes as Done, Gone, Paused, Timed out, or Abandoned; every exit releases owned fast-forward state.](images/fig-24-03-pending-state.svg)
*Figure 24-3. Pending conditions are polled after fields run and have explicit terminal exits.*

A pause is not allowed to masquerade as a timeout. If a VM stops advancing,
the error names `set_running` as the remedy, or `start_vm` for a suspended
entry. Typed keys remain queued, and the message says so; blindly retrying the
same typing call would duplicate input after the machine resumes. A vanished
entry gets a different error, as does a deadline that expires while the VM
continues to run.

The worker is not left waiting forever. It polls for server shutdown, a closed
client socket, and a 90-second reply deadline. On any of those exits it sets
the shared abandonment flag. The manager prunes abandoned pending work before
adding or resolving requests. Sending through a reply channel whose receiver
has gone away is deliberately harmless.

### A Request Owns Fast-Forward

`wait`, `wait_for_text`, and `run_until_break` can set `fast_forward: true`.
The VM then runs without real-time throttling until the request's field target,
text match, or debugger stop. Audio is dropped during that run, but the rest of
the application remains responsive.

Fast-forward belongs to the pending request that started it. When that request
finishes, times out, loses its target, or is abandoned, `release_pending`
stops the unthrottled run. A `run_until_break` also releases its debugger
limits. This ownership rule prevents a disconnected client from leaving the
emulator racing indefinitely. It also means only one call can fast-forward a
given VM at a time; the second is refused rather than merging two unrelated
completion conditions.

## A Tool Built from Tools

`enter_basic` looks like a single high-level operation, but it deliberately
does not add a special back door into BASIC memory. It sends ordinary
`TypeText` and `ScreenText` requests through the same `Backend` trait as every
other tool. Each line, including its Enter key, becomes one deferred typing
operation. When that drains, the tool reads the screen before continuing.

The whole listing is validated first. It may contain at most 8,192 characters;
every character must map to a CoCo key; and every nonblank line must fit the
ROM's line input. That last limit is 249 characters, measured against
`coco3.rom`: all 249 echo, while a 250th keystroke does not. Rejecting the
whole input before the optional `NEW` or first program line avoids leaving a
half-entered program because an invalid character appeared near the end.

```rust,ignore
fn parse_listing(listing: &str) -> Result<Vec<ListingLine<'_>>, String> {
    let length = listing.chars().count();
    if length > MAX_ENTER_BASIC_CHARS {
        return Err(format!(
            "listing is {length} characters; at most {MAX_ENTER_BASIC_CHARS} per call; \
             nothing was typed"
        ));
    }
    key_names::text_taps(listing)?;
    let lines: Vec<ListingLine<'_>> = listing
        .lines()
        .flat_map(|line| line.split('\r'))
        .enumerate()
        .filter(|(_, text)| !text.trim().is_empty())
        .map(|(index, text)| ListingLine {
            number: index + 1,
            text,
        })
        .collect();
    let overlong = lines
        .iter()
        .map(|line| (line.number, line.text.chars().count()))
        .find(|&(_, length)| length > BASIC_LINE_MAX_CHARS);
    // ...
    Ok(lines)
}
```
*Listing 24-5. BASIC input is validated as a transaction before the first key is typed (crates/coco-egui/src/control/enter_basic.rs, lines 101–134, excerpted).*

After each line, `enter_basic` uses the decoded screen and cursor rather than
searching all video RAM for a question mark. BASIC prints an error report,
then `OK`, then waits for input on the following row. The report is therefore
two rows above the cursor. CoCoVM checks that row against `?` followed by a
two-character nonblank code and ` ERROR`, with an optional ` IN <line>` suffix,
and verifies the intervening `OK`. This catches `?SN ERROR` and Disk BASIC's
additional two-character codes without treating an old error elsewhere on the
screen as the result of the new line.

```rust,ignore
fn basic_error(screen: &ScreenSnapshot) -> Option<String> {
    let report_row = screen
        .cursor?
        .row
        .checked_sub(ERROR_REPORT_ROWS_ABOVE_CURSOR)?;
    let report = screen.lines.get(report_row)?.trim_end();
    let prompt = screen.lines.get(report_row + 1)?.trim_end();
    (prompt == OK_PROMPT && BASIC_ERROR.is_match(report)).then(|| report.to_string())
}
```
*Listing 24-6. The cursor anchors BASIC error detection to the line that was just entered (crates/coco-egui/src/control/enter_basic.rs, lines 204–216).*

The result reports how many listing lines were entered and includes the final
screen. On failure it names `NEW` or the listing line being typed, says how far
the operation progressed, and includes the BASIC or control error. Unlike
up-front validation, a runtime control failure can leave earlier lines in
memory; the result states that fact instead of promising rollback it cannot
perform.

## Sitting Beside Claude Code

Claude Code can register the default endpoint with one command:

```sh
claude mcp add --transport http cocovm http://127.0.0.1:6809/mcp
```

When a token is configured, add the required `Authorization: Bearer` header:

```sh
claude mcp add --transport http \
  --header "Authorization: Bearer $COCOVM_CONTROL_TOKEN" \
  cocovm http://127.0.0.1:6809/mcp
```

The shell expands `COCOVM_CONTROL_TOKEN` when the command runs. Claude Code
stores the resulting header value in its MCP configuration; it does not read
the environment variable again for later connections.

The following condensed session shows the useful level of conversation. The
agent writes a three-line program, observes a runtime error, replaces one
line, and verifies the new result. The prose is abbreviated; the tool names
and arguments are the operations CoCoVM exposes.

```text
Claude: I’ll list the machines and use the running VM’s slug.
  list_vms {}

Claude: I’ll replace the current BASIC program.
  enter_basic {new: true,
    listing: "10 A=0\n20 PRINT 10/A\n30 END"}
  → Entered 3 line(s).

Claude: I’ll run it and wait for BASIC’s error report.
  type_text {text: "RUN\n"}
  wait_for_text {pattern: "?/0 ERROR IN 20", timeout_fields: 300}

Claude: Line 20 divides by A, and line 10 initializes A to zero. I’ll
replace line 10, run again, and read the screen.
  enter_basic {listing: "10 A=2"}
  type_text {text: "RUN\n"}
  wait_for_text {pattern: "5", timeout_fields: 300}
  screen_text {}
```

This is debugging at the program's own interface. The agent can see decoded
text, the cursor, a PNG, memory, registers, disassembly, breakpoints,
watchpoints, and recent register trace entries. It cannot infer intent, recover
symbols that were never loaded, or see electrical behavior absent from the
emulator. In a graphics mode, `screen.txt` cannot describe the picture; the
agent needs `screen.png`. A screenshot exposes pixels but not which BASIC
variable produced them. MCP makes evidence available without pretending that
evidence explains itself.

`TODO(screenshot): In Claude Code with the cocovm MCP server registered, capture a conversation after the corrected BASIC program prints 5; show the successful screen resource attachment and at least one visible cocovm tool call, with credentials and unrelated desktop content excluded.`

*Figure 24-4. Claude Code drives a BASIC program and attaches the VM's screen resource.*

## Testing the Boundary

The architecture creates several seams for verification. At the MCP/tool seam,
the `Backend` trait has one method:

```rust,ignore
pub trait Backend {
    fn call(&mut self, req: &Request) -> Result<Reply, ControlError>;
}
```
*Listing 24-7. Tool formatting depends on a one-method backend contract (crates/coco-egui/src/control/tools.rs, lines 32–36).*

Mock backends can assert the exact internal request a tool emits and return a
chosen reply or error. These tests cover argument parsing, schema bounds,
human-readable results, structured JSON, and unexpected reply variants. The
`enter_basic` tests can present a sequence of screens and verify that typing
stops on the first anchored BASIC error without starting a real VM.

Lower down, `control/*_test.rs` exercises HTTP parsing, JSON-RPC rules,
protocol negotiation, sessions, authentication, tool definitions, resources,
key names, and the in-process server. The end-to-end control tests use real
`TcpStream`s against a server bound to a temporary loopback port. They verify
such details as rejecting an unauthorized body before reading it, refusing
unsupported versions, enforcing session rules, accepting or rejecting batches
by version, bounding connections, and shutting down workers.

On the UI side, `manager/control/*_test.rs` builds manager and VM fixtures to
exercise dispatch, lifecycle, media, state, VM descriptions, and pending
conditions. Deferred tests cover completion, pause, timeout, disappearance,
abandonment, progress, and fast-forward cleanup. This is where the crucial
claim “checked after fields run” becomes observable rather than architectural
intent.

Performance has its own scenario. `control-load` starts four concurrent
clients. Each initializes a session and repeatedly calls `list_vms` with a
two-second request timeout. The runner records successes, failures, a
millisecond latency histogram, p95 and p99 buckets, maximum latency, and
samples that exceed the histogram range, while the normal performance harness
also measures manager updates and fields run. The scenario does not prove
every tool fast; it checks that bounded concurrent control traffic coexists
with a live desktop workload and produces a report with successful requests.

There are limits to that evidence. Mocked tool tests prove translation, not
the behavior of a particular ROM. The 249-character BASIC line and the
two-rows-above-cursor rule are explicitly measured against `coco3.rom` and
documented as such; they are not universal hardware laws. The HTTP tests prove
CoCoVM's selected transport subset, not interoperability with every MCP client.
The desktop capture in Figure 24-4 still requires a display session and a real
client, which is why it remains a production TODO rather than a fabricated
image.

## One More Frontend, Not Another Machine

The MCP server begins at a network port, but its interesting design is inside
the application. A connection thread owns protocol parsing and can wait. The
frame loop owns the manager and can advance work without waiting. Between
them, an `Incoming` request and `ReplyHandle` carry owned data across a bounded
queue. Deferred operations become explicit conditions checked after emulated
fields, with cleanup for pauses, timeouts, disconnections, and fast-forward.

That structure is what makes high-level automation trustworthy. `enter_basic`
does not scribble a tokenized program into RAM; it validates the complete
listing, types through the keyboard, waits for the ROM, and reads the ROM's
answer from the display. Screen resources do not invent a separate capture
path; they reuse the same actions as screen tools. Debugger calls share the
same breakpoints and pause state as the window.

From outside, the client sees names, schemas, structured results, and useful
errors. From inside, CoCoVM still sees ordinary manager actions performed at a
safe point in its frame loop. That is the central bargain of the server: the
machine becomes scriptable without becoming two machines.
