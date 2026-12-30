# Afterword: Building an Emulator with AI Agents

Take the cartridge out of a CoCo 3, select the external ROM at `$C000`,
and ask an AI coding agent what the MC6809 will have in D after an
`LDD $C000`. Give it a little help. Tell it that when you read the
cartridge I/O port at `$FF40` with the slot empty, CoCoVM gives you
`$FF`.

You can make a respectable case for `$FFFF`. The slot is empty for both
reads. You can even point to a named constant in the emulator,
`IO_OPEN_BUS`, and use it twice. If you write a test that expects
`$FFFF`, implement the read that way and run the test, you have a
working piece of Rust and a passing test.

You also have the wrong answer. The note beside `ROM_OPEN_BUS` in
`crates/coco-core/src/cart.rs` records the result of comparing instruction
traces with MAME. D gets `$0000`. The two windows on the same empty
connector have different answers to the question “What do I get when
there's nothing there?”

I wanted to see how far AI coding agents could get with a machine like
this one. Part of the fun of choosing an emulator for the experiment
is that the computer comes with its own examiner. The people who wrote
the ROM got to try their programs on the machine. They had no obligation
to tell you everything they found out about it.

You can follow the ROM selection in [Chapter 7, *The Address Space: SAM and the GIME MMU*](ch07-the-address-space.md)
and the cartridge signals in [Chapter 17, *Cartridges and the Multi-Pak Interface*](ch17-cartridges-and-the-multi-pak.md).
Trace a read in each window. Which select line reaches the slot each time?

## The Experiment and Its Rules

The [Preface](preface.md) gives you my other reason for choosing the
CoCo 3. It was the computer I grew up with. The emulator's `README.md`
names the agents in the experiment, Claude, Codex and DeepSeek, and the
ways to check their work against the machine. You can look up a bit in
a technical manual, see what the shipping ROM does with it and compare
a run with MAME or XRoar.

Those are three different jobs. A manual can tell you which bit selects
a clock. The ROM can show you that a program selects it and how long
the program leaves it selected. A trace can tell you that by the time
the program reads a register, two machines have come to different
conclusions about how much time has passed. You have to decide which
question you're trying to answer before you send anybody off to look.

Suppose you ask an agent to make the empty slot read correctly. It has to
decide what “correctly” means, find the code, change it and write a test.
By the time you see the patch, the same guess may appear in a comment, a
constant and an assertion. It takes a little effort to see that you have
exactly as much evidence for the number as you had when you started.

Try asking a smaller question first. “With the external ROM selected
and the slot empty, what does the CoCo 3 read at `$C000`? Show me where
you found it.” You can judge the answer before you have any Rust to
read. If the reply tells you all about `$FF40`, you can send it back
for the other address.

## Four Jobs

The files in `.claude/agents/` are short enough to read over coffee.
Each gives an agent a job, tells it when to stop and says what the next
agent needs to hear. They also tell you something about the difficulties
of getting an answer out of a shelf of old computer manuals. One scan
has lost the cycle tables. In another document the text extractor reads
across both columns a line at a time. Imagine looking up a register
number in the left column and getting the description from the right.

### Looking It Up

The first job belongs to `hw-verify`. It can read the manuals, look up a
routine in the disassembly of BASIC, inspect the ROM itself and follow
the corresponding code in MAME. It has read-only instructions. Here is
the part of the job description that specifies what comes back.

```text
Report format: one finding per claim — VERIFIED (with source + page/line/
function name + short quote), CONTRADICTED (both versions, which to trust and
why), or UNVERIFIABLE (what you searched). Flag every discrepancy between
sources. Chip names ALL CAPS. Your final message is consumed by another model:
raw findings, no preamble.
```
*Listing Aft-1. How to report a hardware claim (`.claude/agents/hw-verify.md`, lines 48–52).*

Consider the GIME timer in [Chapter 25, *Verifying Against Reality*](ch25-verifying-against-reality.md). If you go hunting for the
period of its fast clock, you can come home with a citation for 70 ns.
You can also come home with a citation for 279.365 ns. Pick the first
and your timer will run about four times as fast as it does with the
second.

The interesting part of a `CONTRADICTED` report is that you get to keep
both numbers. You can work out what each would imply. At normal speed
one MC6809E cycle lasts about 1,117 ns. You ought to get about 16 ticks
of the first clock in that time or four of the second. Now you know what
to look for when you open the reference emulator. The comment in
`crates/coco-core/src/machine.rs` records the check against MAME's
`gime.cpp`. CoCoVM uses four. The disagreement is still there for you
to read in `DESIGN.md`.

### Writing the Change

The next job, `coco-impl`, takes the findings along with the request
for a change. This is the instruction I'd keep if I had room for only
one paragraph of the file.

```text
- **Never invent hardware behavior.** If the spec you were given is missing a
  register address, bit meaning, or timing fact, STOP and report exactly what
  is missing instead of guessing. The main thread will verify and re-prompt.
```
*Listing Aft-2. When to stop writing Rust (`.claude/agents/coco-impl.md`, lines 18–20).*

“Four ticks per cycle” leaves out a word that matters. Which cycle?
You can double the speed of the CoCo 3's processor. If the agent has
only the number four, it has a perfectly reasonable question to send
back to the caller. Does the timer speed up too?

Once you know that the timer's clock stays fixed, you can follow the
arithmetic in `crates/coco-core/src/machine/run.rs`. At the end of a
scanline the emulator multiplies the line's CPU cycle budget by four
at normal speed and by two at double speed. You can review that change
with a pencil. In the time the processor used to take to run one cycle,
it now runs two. The timer gets its four ticks either way.

### Running the Checks

It costs very little to specify the next job. The `quick-check` agent
runs the workspace tests, Clippy and the formatting check. If a test
fails, it runs the failing suite again with the output filters off so
you get the assertion that failed. It leaves the files alone. You can
hand the same failure to somebody else.

Try reviewing one of the tests that `quick-check` runs. Open
`crates/coco-core/tests/step_fidelity.rs`. A test loads the timer,
runs a branch back to itself 50 times with `step_instruction` and checks
that the count has gone down. Its companion steps the raw processor
500 times and checks that the count has stayed put. Together they catch
a debugger that leaves the rest of the machine behind when you step an
instruction, or a raw CPU step that inadvertently runs the devices.

Now look at the less-than sign in the first of those checks. How many
different clocks could make that assertion pass? If you want to review
the choice of four, you still have to go back to the evidence for four.

### Explaining a Failure

The Claude role files assign Haiku to the routine checks, Sonnet to
verification and implementation, and Opus to `trace-debug`. The
expensive job begins when you have several explanations for a failure
and a plausible fix for each. Here is the part that makes it expensive.

```text
Rules: reproduce before theorizing; state your hypothesis and the experiment
that would falsify it before running it; when you find the cause, verify it
explains EVERY observed symptom, not just the loudest one. Follow project
conventions if you edit (named constants, ALL CAPS chip names, tests for the
regression). `cargo test --workspace` green before finishing. No git
state-modifying commands. Final message: root cause, evidence chain, and
what you changed (or recommend changing) — consumed by another model.
```
*Listing Aft-3. What a diagnosis has to explain (`.claude/agents/trace-debug.md`, lines 37–43).*

Go back to the empty slot. Suppose the explanation is that CoCoVM
assembles the two bytes of D in the wrong order. You can rule that one
out before you touch the processor. Exchange the bytes of `$FFFF` and
you still have `$FFFF`. A more promising experiment is to look at the
two bytes the bus supplies, then try the same load from RAM containing
two different, known bytes. You can tell a great deal about a proposed
fix by asking where else you ought to see the fault.

There is a detail worth knowing about the traces that `tools/tracediff.py`
compares. Each row shows the registers *before* the instruction executes.
When you find the first row where the traces disagree about A or B, go
back a row to see what loaded them. You can spend quite a while studying
an innocent instruction if you start on the wrong line.

## Before and After a Pull Request

By the time a change reaches review, you can ask another person or
another model to try to break the argument for it. The CoCoVM
`pr-challenger` instructions in `.codex/agents/pr-challenger.toml` ask
for a concrete objection and allow the reviewer to approve the change
outright. The instructions pair that review with `idiomatic-rust`.
One question to put to a reviewer of the cartridge change would be
whether the patch also changes what an empty slot returns at `$FF40`.
You can get the ROM read right and break the I/O read in the same edit.

There is one more check in a local Claude session. The settings in
`.claude/settings.json` arrange for a shell script to run before the
command that opens the pull request. The script compares the branch
with its base, checks for stray files and sends the diff to a fresh
Claude process with its tools disabled. It asks for a narrow reading
of the patch, looking for broken logic or new behavior that has no
test at all.

```sh
verdict=$(printf '%s' "$prompt" | claude -p --model "$MODEL" --tools "" 2>&1) || deny "pr-gate: headless review failed to run:"$'\n'"$(printf '%s' "$verdict" | tail -5)"
first=$(printf '%s' "$verdict" | grep -m1 -E '^(PASS|FAIL)' || true)
case "$first" in
  PASS*) exit 0 ;;
  FAIL*) deny "pr-gate FAIL:"$'\n'"$verdict" ;;
  *) deny "pr-gate: no PASS/FAIL verdict from the review:"$'\n'"$(printf '%s' "$verdict" | head -20)" ;;
esac
```
*Listing Aft-4. The local decision to let the command run (`.claude/hooks/pr-gate.sh`, lines 64–70).*

Look at the last arm of the `case`. A review that produces a page of
thoughtful prose and forgets to give a verdict holds up the command.
So does a reviewer that fails to start. The script can enforce that
much. It takes the earlier reviews on trust, and the reviewer sees at
most the first 200,000 bytes of the diff. In a Kelos agent pod the
script exits at the top because the pod has its own pre-PR review.

Opening a pull request makes the change available for another reading.
At that point a reviewer can ask to see the two traces, follow a
citation or try the change on a different machine. For the timer I'd
want to know what an actual CoCo 3 did with the same program. Agreement
with MAME is a reason to choose a value and a useful place to start
that experiment.

> **TODO(owner)** Describe who reviewed each open pull request, what
> happened on a follow-up push and one change a reviewer caught.

## What to Keep

A comment can preserve two conflicting clock periods for years. It's
harder to recover the cost of believing a wrong number. The timer
comments tell you where to look up the clock. They give you no way to
tell how long anybody spent chasing a bug, or even who first suggested
the number.

> **TODO(owner)** Tell the story of the confident wrong number that
> cost a week. What was the claim, what did it send you looking for,
> and what observation finally settled it?

> **TODO(owner)** Give your verdict on the experiment. Which jobs did
> you keep handing to agents, which did you take back, and what would
> you do differently on the next machine?

If you're about to build your own emulator, try one small experiment
before you give an agent a whole chip to write. Pick a question for
which you can get an answer independently. Write down what you expect
to see and what would change your mind. Give the agent the question
and keep your answer to yourself. When the two answers come back,
follow both of them to their sources, especially if they agree.

You might start with an empty cartridge slot. Leave it empty, move
the address from `$C000` to `$FF40` and ask again. It's a considerable
amount of trouble to go to for a computer with nothing plugged into
it. By now you know how much there is to learn from what it does
when you ask for nothing.
