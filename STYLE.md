# Style guide

How *Emulating the Color Computer* is written. The goal is a book a working
programmer enjoys reading on a weekend and keeps on the desk afterwards:
precise, warm, unhurried, never padded.

## Voice

- Address the reader as *you*. The author speaks as *I* only in the preface
  and afterword; everywhere else, *we* means the reader and the author
  working through something together ("we can now read the register back").
- Present tense for what the hardware and the code do. Past tense for
  history and for stories about how a bug was found.
- Confident and plain. Say what a thing is, then why it is that way. Prefer
  a concrete number to an adjective: "about 57 cycles per scanline", not
  "very few cycles".
- Light humour is welcome when it comes from the material (a register that
  reads back garbage, a manual that contradicts itself). No jokes at the
  reader's expense, no exclamation marks, no "simply", "just", "obviously".
- Curiosity over judgement. Tandy's engineers made trade-offs under cost
  pressure; explain the trade-off rather than mocking the result.
- American English spelling throughout ("color", "analog", "modeled"), even
  though the chip is the MC6847 *Video Display Generator* and the hardware
  documents are British in places.

## What a chapter looks like

Every chapter follows the same rhythm, so the reader always knows where
they are:

1. **An opening** of half a page to a page that says why the topic matters
   and what the reader will be able to do at the end. Start from something
   observable: a screen, a sound, a bug, a register.
2. **The hardware**: what the real chip or circuit does, in the terms the
   original manuals use, with a diagram.
3. **The software's view**: how BASIC, OS-9 or a game uses that hardware,
   with a short program or a ROM routine the reader can run or trace.
4. **The emulation**: how CoCoVM models it, read directly from the code,
   with listings. Explain the design choice and the alternative it
   rejected.
5. **Verification**: how we know the model is right (a test, a trace diff,
   a manual page, a measurement), and what is still unverified.
6. **A closing** of a few paragraphs that ties back to the opening and
   points to the next chapter.

Not every chapter needs every step in that order, but a chapter that skips
one should do it on purpose. Reference-style material (register tables,
opcode maps, file formats) belongs in appendices or in a clearly marked
table, not in the running text.

## Sidebars and callouts

- A **sidebar** tells a story or gives background the main thread does not
  need: a bit of history, a war story from a trace diff, a comparison with
  another emulator. Mark it as a block quote whose first line is a bold
  title: `> **The 70 nanoseconds that were wrong**`. Keep it under a page.
- **Callouts** are block quotes with one of three bold labels:
  `> **Note:**` (useful aside), `> **Tip:**` (something to try), and
  `> **Warning:**` (data loss, a trap, or an unverified claim). Use at most
  two or three per chapter.

## Listings

- Listings are verbatim excerpts of the emulator at the pinned commit (see
  `CLAUDE.md`). Trim with a `// ...` line where code is left out; never
  paraphrase code and present it as the original.
- Keep a listing under 40 lines. If the idea needs more, split it into two
  listings with prose between them.
- Fence with ```` ```rust,ignore ```` for Rust, ```` ```basic ```` for Color
  BASIC, ```` ```asm ```` for 6809 assembly, ```` ```toml ````,
  ```` ```json ```` and ```` ```sh ```` as appropriate.
- Caption every listing on the line after the fence, in italics, numbered
  per chapter, with the file and line range:
  `*Listing 5-3. The indexed sub-mode dispatch (crates/mc6809/src/addressing.rs, lines 94–130).*`
- Explain a listing in prose before or after it; never leave one to speak
  for itself. Point at specific lines ("the `match` on the low nibble").

## Figures and screenshots

- Diagrams are SVG, screenshots PNG, both in `src/images/`. Name them
  `fig-CC-NN-<slug>` (`fig-07-02-mmu-translation.svg`).
- Place an image on its own line and caption it on the next line in
  italics, numbered per chapter:
  `*Figure 7-2. How the GIME turns a 16-bit CPU address into a physical address.*`
  Image alt text repeats the caption's first sentence.
- A diagram uses the book's palette: light fills (`#E8F0FE` blue, `#E6F4EA`
  green, `#FFF4E5` orange, `#F1F3F4` grey), `#5F6368` strokes and secondary
  text, `#202124` text, a sans-serif font. One idea per figure; a figure
  that needs a legend is probably two figures.
- Screenshots show the emulator at its default settings unless the text
  says otherwise. Crop to the window; no desktop background.

## Numbers, names and notation

- Hexadecimal in the CoCo's own notation in prose and in BASIC or assembly:
  `$FF20`, `$8C1B`. In Rust listings it is whatever the code says
  (`0xFF20`). Binary as `%0110`. Decimal with thousands separators
  (`894,886 Hz`).
- Register and bit names as the manuals spell them: INIT0, MMUEN, HRES,
  CA1, DSKREG. Chip names in capitals: MC6809E, MC6883 SAM, MC6847 VDG,
  MC6821 PIA, GIME, WD1773, MSM6242.
- *Field* is one vertical pass of the beam (about 60 per second on NTSC).
  *Frame* is what the desktop application draws. Keep them apart.
- *CoCo 1*, *CoCo 2*, *CoCo 3*; *the CoCo* when all three are meant. *The
  Color Computer* in formal passages. Never *Coco*.
- *Machine* is a saved configuration in the manager; *VM* or *virtual
  machine* is a running one. The emulator is *CoCoVM*; the core crate is
  `coco-core` in constant width.
- Constant width for identifiers, paths, commands, keys the user types
  (`CLOADM`, `POKE 65497,0`) and file names. Italics for a term the first
  time it is defined and for emphasis, sparingly. Bold for UI labels the
  reader clicks (**New Machine**, **Suspend and close**).

## Cross-references

- Refer to chapters by number and title the first time ("Chapter 8,
  *Keeping Time*"), by number afterwards. Refer to figures and listings by
  their numbers.
- Link within the book with relative Markdown links to the chapter file
  (`[Chapter 8](ch08-keeping-time.md)`); mdBook and pandoc both resolve
  them.
- Link to the emulator's code with the file path in constant width, never
  with a URL to a line on GitHub (the line moves; the pinned commit is in
  `CLAUDE.md`).

## Things to avoid

- Marketing language, superlatives and comparisons that put other
  emulators down. Other emulators are references we learn from.
- Claims the code or a cited document does not support. When unsure, say
  what the code does and that the hardware behaviour is unverified.
- Walls of code and walls of bullets. Prose carries the argument; lists
  carry parallel items.
- Repeating the outline. Chapter openings say what the reader gets, not
  which sections follow.
- Headings deeper than three levels in a chapter.
