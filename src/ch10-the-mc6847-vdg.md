# The MC6847 VDG: Text, Semigraphics, and PMODE

A stock Color BASIC screen looks uncomplicated: 32 characters across, 16 down, bright green marks on dark green. Change one byte in screen memory, though, and that cell can become an inverse character or four colored blocks. Change a few mode lines and the same memory becomes a bitmap. Change only half of the mode—tell the video chip one thing and the address generator another—and the picture folds into repeated half-rows.

That last result is the useful surprise. The CoCo 1 and CoCo 2 do not have one device called “video.” The MC6847 Video Display Generator decides what a byte means and when it wants another. The MC6883 Synchronous Address Multiplexer, or SAM, decides which RAM byte answers each request. PIA1 supplies the VDG's mode and palette-select lines. A faithful emulator must keep those decisions separate, because software can program them separately.

By the end of this chapter, you can decode a text or semigraphics byte, relate Color BASIC's `PMODE` numbers to the VDG's graphics modes, follow a screen address through the SAM counter, and explain how CoCoVM turns the result into its 640 by 240 canonical canvas. You can also recognize the model's boundaries: some exotic semigraphics modes are absent, one MC6847T1 attribute is unmodeled, and CoCo 1/2 scanout currently observes a field-end snapshot rather than live RAM.

## One Active Rectangle, Several Interpretations

The MC6847's active picture is always 256 dots by 192 scanlines. In alphanumeric mode, it divides that area into 32 columns by 16 rows. Each cell occupies 8 by 12 dots, so the arithmetic lands on the same 256 by 192 rectangle. In graphics mode, the logical image may be only 64 or 128 pixels wide, or only 64 or 96 rows high. The VDG stretches those samples to fill the rectangle.

Around the active picture is a border. Text and semigraphics use black on a CoCo 1 or CoCo 2. Graphics uses green when CSS is clear and buff when CSS is set. The CoCo 3 has no MC6847, but its GIME provides compatible modes and derives their border through its own legacy rules. The distinction matters when a program changes mode in the middle of a field.

The color vocabulary is small. Four-color modes choose either green, yellow, blue, and red or buff, cyan, magenta, and orange. Two-color modes choose black with green or black with buff. Text has dark and bright green or dark and bright orange. The fixed RGBA values in CoCoVM come from MAME's MC6847 palette; a CoCo 1 or CoCo 2 has no programmable palette registers. The GIME compatibility path uses the corresponding GIME palette registers instead.

The canvas is larger than the VDG picture. CoCoVM presents every machine through a 640 by 240 RGBA raster. A legacy field occupies the 512-pixel non-wide span from x=64 through x=575. Each VDG dot is therefore written twice horizontally. The 192-line body begins at canvas row 25, leaving the rest for border. Figure 10-1 starts smaller, with the byte that supplies one text cell.

## A Byte Becomes a Character

In ordinary alphanumeric mode, bits 5–0 select one of 64 glyphs. The code space is not ASCII, although it is easy to translate: `$00` through `$1F` display `@` through `_`, while `$20` through `$3F` display space through `?`. Bit 6 requests inverse video. Bit 7 changes the interpretation completely, from a glyph to semigraphics.

![A screen byte selects a six-bit glyph, inverse video, or semigraphics.](images/fig-10-01-screen-byte.svg)
*Figure 10-1. A screen byte selects a six-bit glyph, inverse video, or semigraphics.*

An 8 by 12 font row is stored as one byte, most significant pixel first. CoCoVM chooses foreground or background for each bit and doubles the resulting dot when it writes the canvas. Inverse video swaps those two colors; it does not select another glyph.

```rust,ignore
pub fn decode_alpha_char(code: u8) -> char {
    let code = code & GLYPH_CODE_MASK;
    if code < 0x20 {
        (b'@' + code) as char
    } else {
        (b' ' + (code - 0x20)) as char
    }
}
// ...
let glyph_code = code & GLYPH_CODE_MASK;
let inverse = code & INVERSE_BIT != 0;
let lowercase_capable = matches!(generator, AlphaGenerator::MC6847T1 | AlphaGenerator::GIME);
let true_lowercase =
    lowercase_capable && !inverse && ff22 & VDG_GM0_INTEXT != 0 && glyph_code < 0x20;
```
*Listing 10-1. The low six bits form the character code, while chip variant, inverse, and GM0 decide whether the lowercase font range applies (crates/coco-core/src/video/text.rs, lines 45–52 and 115–119, excerpted).*

The original MC6847 has 64 internal glyphs. It has uppercase letters, digits, punctuation, and symbols, but no lowercase alphabet. A later CoCo 2B can carry the MC6847T1. On that chip, PIA1 port B bit 4 acts as GM0 in text mode. With GM0 set, inverse clear, and a code below `$20`, the T1 selects one of 32 extra glyphs. Those positions contain lowercase letters and a few symbols. The renderer also swaps foreground and background for this true-lowercase form, following the character map used by the reference implementation.

The GIME's compatible alphanumeric mode follows the T1's lowercase selection rule but does not borrow the T1 bitmap. A real CoCo 3 has no VDG. CoCoVM therefore has three explicit character generators: original MC6847, MC6847T1, and GIME. Their `O` glyphs are observably different, and the tests compare exact pixels so a configuration shortcut cannot quietly substitute one for another.

One related T1 behavior remains outside the model. PIA1 port B bit 5 can drive a second color inversion in alphanumeric mode. The source marks that knob as known real hardware behavior not modeled by CoCoVM. The plain MC6847's INT/EXT external character-ROM function is also not modeled; the emulator always uses the internal generator.

## Four Blocks, Six Blocks

Set bit 7 in a screen byte and the cell becomes semigraphics. In Semigraphics 4, the low nibble is a 2 by 2 bitmap. Two bits control each horizontal band: left and right for the upper half, then left and right for the lower half. Bits 6–4 select one of eight colors. An unset block is black.

Semigraphics 6 divides the same cell into two columns by three rows. Bits 5–0 are the six blocks, and bits 7–6 select a color. There is an electrical catch: bit 7 is also the A/S input that selects semigraphics, so only color codes whose high bit is one can arrive as SG6 cells. CSS chooses which four-color set supplies the result.

![Semigraphics 4 divides an 8 by 12 cell into 2 by 2 blocks, while Semigraphics 6 divides it into 2 by 3.](images/fig-10-02-semigraphics-cells.svg)
*Figure 10-2. Semigraphics 4 divides an 8 by 12 cell into 2 by 2 blocks, while Semigraphics 6 divides it into 2 by 3.*

```rust,ignore
let sg6 = generator == AlphaGenerator::MC6847 && ff22 & VDG_GM0_INTEXT != 0;
let (color_index, pattern, row_height) = if sg6 {
    (
        ((code >> SG6_COLOR_SHIFT) & SG6_COLOR_MASK) as usize
            + usize::from(ff22 & VDG_CSS != 0) * SG6_COLOR_SET_SIZE,
        code & SG6_PATTERN_MASK,
        SG6_ROW_HEIGHT,
    )
} else {
    (
        ((code >> SG4_COLOR_SHIFT) & SG4_COLOR_MASK) as usize,
        code & SG4_PATTERN_MASK,
        SG4_ROW_HEIGHT,
    )
};
```
*Listing 10-2. The original MC6847 selects SG6 when INT/EXT is high; the MC6847T1 and GIME decode the same byte as SG4 (crates/coco-core/src/video/text.rs, lines 79–93).*

That chip check is intentional. The original MC6847 provides SG6 when its INT/EXT line is high. The MC6847T1 and the GIME omit SG6, so CoCoVM falls back to SG4 for the same byte. Tests place a diagnostic byte in the first cell and compare the exact horizontal band: middle-third for the original part, upper half for the T1.

The broader MC6847 family can produce Semigraphics 8, 12, and 24 with external character-generator arrangements. They are not modeled here. CoCoVM supports the modes wired and exercised by its Color Computer configurations: SG4 everywhere and SG6 on the original MC6847. This is a model boundary, not a claim that the named modes never existed.

Semigraphics is valuable to software because it keeps the text memory layout. A 512-byte screen still holds 32 by 16 cells, and a program can mix letters with colored blocks byte by byte. There is no separate tile map or attribute plane. The VDG sees the A/S level attached to each fetched byte and changes interpretation for that cell.

## Eight Graphics Decodes, Five PMODE Numbers

Set A/G, PIA1 port B bit 7, and the VDG treats the stream as packed pixels. GM2–GM0 occupy bits 6–4. They select eight decodes: four *color graphics* modes with two bits per pixel and four *resolution graphics* modes with one bit per pixel. Motorola's names run from CG1 through CG6 and RG1 through RG6, with gaps in the numbering because the suffix describes a family convention rather than a dense index.

Color BASIC exposes only five of those combinations as `PMODE 0` through `PMODE 4`. `PMODE 0` is RG2, `PMODE 1` is CG3, `PMODE 2` is RG3, `PMODE 3` is CG6, and `PMODE 4` is RG6. The lower GM values, CG1 through CG2 and RG1, remain reachable by direct register programming.

![The VDG graphics modes differ in logical resolution, packed color depth, and screen storage.](images/fig-10-03-graphics-modes.svg)
*Figure 10-3. The VDG graphics modes differ in logical resolution, packed color depth, and screen storage.*

| GM2–GM0 | VDG mode | Color BASIC | Logical image | Colors | Bytes per row | Screen bytes |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `%000` | CG1 | — | 64 × 64 | 4 | 16 | 1,024 |
| `%001` | RG1 | — | 128 × 64 | 2 | 16 | 1,024 |
| `%010` | CG2 | — | 128 × 64 | 4 | 32 | 2,048 |
| `%011` | RG2 | `PMODE 0` | 128 × 96 | 2 | 16 | 1,536 |
| `%100` | CG3 | `PMODE 1` | 128 × 96 | 4 | 32 | 3,072 |
| `%101` | RG3 | `PMODE 2` | 128 × 192 | 2 | 16 | 3,072 |
| `%110` | CG6 | `PMODE 3` | 128 × 192 | 4 | 32 | 6,144 |
| `%111` | RG6 | `PMODE 4` | 256 × 192 | 2 | 32 | 6,144 |

```rust,ignore
let gm = (ff22 & VDG_GM_MASK) >> VDG_GM_SHIFT;
let (logical_w, rows, four_colour) = match gm {
    0 => (64, 64, true),    // CG1
    1 => (128, 64, false),  // RG1
    2 => (128, 64, true),   // CG2
    3 => (128, 96, false),  // RG2  (PMODE 0)
    4 => (128, 96, true),   // CG3  (PMODE 1)
    5 => (128, 192, false), // RG3  (PMODE 2)
    6 => (128, 192, true),  // CG6  (PMODE 3)
    _ => (256, 192, false), // RG6  (PMODE 4)
};
let bpp = if four_colour { 2 } else { 1 };
```
*Listing 10-3. PIA1's three GM bits determine width, row count, and packed color depth independently of the SAM (crates/coco-core/src/video/graphics.rs, lines 74–87, excerpted).*

Pixels are packed most significant first. A one-bit byte supplies eight pixels; a two-bit byte supplies four. The renderer calculates a horizontal scale from 256 divided by the logical width, then multiplies by the canvas's two-pixel scale. A CG1 pixel therefore covers eight canvas pixels: four VDG dots, each doubled. Vertically, 64-row modes repeat each logical row three times and 96-row modes repeat it twice. The 192-row modes need no repetition.

CSS, PIA1 port B bit 3, does not change geometry. In a two-color mode it selects palette indices 8 and 9 or 10 and 11: black/green or black/buff. In a four-color mode it selects indices 0–3 or 4–7: the green set or the buff set. Graphics borders follow CSS as well.

TODO(screenshot): Capture the same `PMODE 4` bitmap in CoCoVM twice, once with CSS clear for black and green and once with CSS set for black and buff; crop both emulated screens and place them side by side as Figure 10-5.

The two-color RG6 mode also participates in NTSC artifact color, but that belongs to [Chapter 12, *Through a Television*](ch12-through-a-television.md). This chapter follows the digital samples before composite encoding changes their apparent colors.

## The Other Half of the Mode

The VDG knows how many samples it requests and how to decode them. It does not own the CoCo 1/2 RAM address counter. The discrete MC6883 SAM watches the VDG's DA0 signal and horizontal and field sync, then produces the physical address. Its F0–F6 bits choose the display base in 512-byte units. Its V0–V2 bits choose the counter's divider and carry behavior.

Software programs every SAM bit by writing an address. From `$FFC0` through `$FFDF`, each even address clears one bit and the following odd address sets it; the written data is irrelevant. V0–V2 occupy the first three pairs. F0–F6 occupy the next seven. A display page value of 2 therefore starts at `$0400`, while 3 starts at `$0600`.

The SAM does not receive a convenient byte index from the VDG. It observes only changes of DA0. When the logical request toggles that low address bit, the SAM advances its low nibble. Carries pass through X and Y divider phases selected by V. Horizontal sync clears part of the counter and may generate another carry. Field sync reloads the F-derived base and clears both divider phases.

![The SAM reconstructs video addresses from DA0 transitions, horizontal sync, and V-selected divider phases.](images/fig-10-04-sam-video-counter.svg)
*Figure 10-4. The SAM reconstructs video addresses from DA0 transitions, horizontal sync, and V-selected divider phases.*

```rust,ignore
pub fn sample(&mut self, vdg_address: usize) -> u16 {
    if (vdg_address as u16 & COUNTER_DA0) != (self.counter & COUNTER_DA0) {
        self.increment_low_nibble();
    }
    self.counter
}

pub fn horizontal_sync(&mut self) {
    if self.video_mode == VIDEO_MODE_DMA {
        return;
    }
    if self.video_mode & VIDEO_MODE_LOW_BIT != 0 {
        self.clear_low_counter(COUNTER_LOW_NIBBLE, COUNTER_B3, true);
    } else {
        self.clear_low_counter(COUNTER_LOW_FIVE, COUNTER_B4, false);
    }
}
```
*Listing 10-4. A DA0 edge advances the low counter, while horizontal sync applies the selected clear-and-carry rule (crates/coco-core/src/sam.rs, lines 107–126).*

The X divisors for V=0 through 7 are 1, 3, 1, 2, 1, 1, 1, 1. The Y divisors are 12, 1, 3, 1, 2, 1, 1, 1. Those short tables encode the row repetition and half-row behavior. When software uses the stock GM/V pairing, the stream is contiguous for every logical row. The eight stock pairings are V=1, 1, 2, 3, 4, 5, 6, and 6 for GM=0 through 7.

V=7 is DMA mode. Horizontal sync does not reset or carry the counter, so addresses continue linearly. It is not the stock pairing for RG6; `PMODE 4` normally combines GM=7 with V=6.

### Mismatches Are Real Inputs

Many emulators are tempted to collapse GM and V into one enum called “video mode.” That works for BASIC's normal pairings and fails as soon as a program changes only one side. The hardware does not repair the mismatch, and neither does CoCoVM.

Take RG6, which asks for 32 bytes on each of 192 lines, and pair it with V=3. V=3's horizontal behavior is designed around a different request pattern. After the first 16 addresses, the counter's low half wraps so the second half of the displayed line rereads the first. On the next scanline it reads the next 16-byte half-row twice. The picture is not a conventionally stretched bitmap; it is the direct consequence of two independent counters seeing incompatible rhythms.

TODO(screenshot): Capture CoCoVM displaying an RG6 test pattern with the deliberately mismatched SAM setting V=3, clearly showing each 16-byte half-line repeated, as Figure 10-6.

CoCoVM preserves that effect by sampling all 192 physical scanlines. It asks the decoded VDG mode for the logical request base, passes every request to `SAMVideoAddressStream`, reads the returned physical address, and applies horizontal sync after the line.

```rust,ignore
let video_mode = self.bus.sam.v_bits();
let mut stream =
    crate::sam::SAMVideoAddressStream::new(self.bus.sam.display_base() as u16, video_mode);
self.graphics_scratch
    .resize(video::ACTIVE_H * mode.bytes_per_row, 0);

let lines_per_row = video::ACTIVE_H / mode.rows;
for line in 0..video::ACTIVE_H {
    let logical_base = line / lines_per_row * mode.bytes_per_row;
    let data_base = line * mode.bytes_per_row;
    for sample in 0..mode.bytes_per_row {
        let address = stream.sample(logical_base + sample);
        self.graphics_scratch[data_base + sample] = self.bus.sam_video_read(address);
    }
    stream.horizontal_sync();
}
```
*Listing 10-5. CoCoVM resolves each VDG request through the independently configured SAM stream before painting it (crates/coco-core/src/machine/render.rs, lines 362–378).*

This is also where RAM size enters. The SAM masks video addresses to 12, 14, or 16 bits from its memory-size state. Full 4K/16K/32K/64K memory decoding is a known gap elsewhere in the SAM model, but the video read uses the implemented mask rather than a flat unchecked index.

## Painting a Field

Once the bytes have been selected, painting is deliberately mechanical. CoCoVM fills the 640 by 240 framebuffer with the border color, visits each of the 192 active rows, and hands the 512-pixel span to a text or graphics line painter. Text selects 32 cells and one of 12 glyph rows. Graphics extracts one- or two-bit pixel values and looks them up in a two- or four-entry color table.

The two machine families differ in *when* those bytes are observed. A CoCo 1 or CoCo 2 is currently rendered at field end. Text copies 512 bytes through the bus; graphics builds a sampled scratch buffer through the SAM stream. Register state and RAM therefore act as a whole-field snapshot. A write during the field cannot split the displayed picture at the physical scanline where it occurred.

The source calls this limitation out with a TODO for per-scanline CoCo 1/2 scanout. It is important enough to state plainly: the addressing and pixel decode are tested, but raster effects that depend on mid-field writes are not faithfully timed on those variants.

The CoCo 3 path paints every scanline as execution reaches it. At field start it latches whether the field is GIME-native or compatible. During a compatible field, it reads PIA1 mode bits, palette, and border live for each line; fetches the current row through the MMU-aware bus; and advances its legacy vertical counter. A register write can therefore affect the following line. The GIME uses a row model rather than the discrete CoCo 1/2 `SAMVideoAddressStream`, because the CoCo 3 has no MC6883 and MC6847 pair performing that work.

Both paths land in the same geometry. `active_rect` reports x=64, y=25, width=512, and height=192 for a CoCo 1 or CoCo 2. A CoCo 3 compatible field uses the same non-wide horizontal span, while its vertical placement follows the GIME LPF setting. This common canvas lets the frontend scale, composite, capture, and map pointer coordinates without learning every legacy resolution.

## Fonts with a Paper Trail

Pixel-exact text requires the actual character shapes, not a modern font that looks close. `crates/coco-core/src/font6847.rs` contains the original MC6847's 64 glyphs and the MC6847T1's 96 glyphs, each as 12 row bytes. The ordinary and T1 fonts even place their visible strokes at different vertical offsets. `crates/coco-core/src/font_gime.rs` separately contains the GIME compatible low-resolution font.

The tables come from MAME: `vdg_fontdata8x12`, `vdg_t1_fontdata8x12`, and the GIME `lowres_font`. They are BSD-3-Clause material credited to Nathan Woods. CoCoVM's `NOTICE.md` names the source files, copyright, and license. The fixed MC6847 palette and artifact decoder carry the same kind of provenance. Keeping that record beside the code matters twice: it permits redistribution, and it tells a future maintainer which “almost identical” glyph table is actually authoritative for this model.

The chapter does not reproduce a ROM dump or a manual scan. It describes the tables and quotes only the emulator code needed to explain their selection. That follows the project's boundary between verifiable implementation and copyrighted machine material.

## Pixel Probes and Address Sequences

The verification suite works at two layers. `crates/coco-core/tests/sam_video_stream.rs` treats the SAM stream as a deterministic sequence generator. It proves that repeated DA0 levels do not advance, numeric skips do not make the counter catch up, field reset restores the base and divider phases, V=1 and V=2 repeat rows at their expected cadence, V=7 ignores horizontal sync, and all eight stock GM/V pairings produce contiguous logical rows.

Exact mismatch tests are especially useful. For V=3 with 32 requests, the expected address list is `$0000` through `$000F` twice, followed on the next line by `$0010` through `$001F` twice. `crates/coco-core/tests/render_coco12/graphics_stream.rs` carries that sequence through a complete `Machine`, writes different bits at the first and seventeenth bytes, runs a field, and probes the rendered pixels to prove that the second half rereads the first.

The files under `crates/coco-core/tests/render_coco12/` probe colors, borders, fonts, lowercase, semigraphics, and machine variants. They check exact RGBA values from the fixed palette rather than merely asking whether a pixel is nonblack. They compare complete 8 by 12 glyph bitmaps for the original MC6847, the T1, and the GIME. They distinguish SG6's middle-third band from SG4's upper half. They also verify that a CoCo 3 compatible field uses the GIME font rather than either VDG font.

These tests support narrow claims. They show that CoCoVM implements its recorded reference behavior and that the pieces remain connected through the machine. They do not verify every MC6847 family mode on physical hardware. Semigraphics 8, 12, and 24 remain absent; T1 secondary inversion remains absent; plain-chip external character ROM remains absent; and CoCo 1/2 mid-field effects remain limited by snapshot rendering.

The ordinary green prompt from the opening is now a pipeline rather than a picture. A byte supplies a glyph code and attributes. PIA1 tells the display generator how to interpret it. The VDG produces sample requests. The SAM turns DA0 edges and sync into RAM addresses. The renderer chooses a licensed font or packed-pixel decoder, doubles dots into a shared canvas, and surrounds the result with the correct border.

Keeping those stages separate explains both the intended screen and the broken-looking one. It also prepares us for the CoCo 3, where the GIME preserves a compatible face while replacing the machinery underneath. [Chapter 11, *The GIME*](ch11-the-gime.md) follows that replacement into programmable palettes, wider modes, and a different address generator.
