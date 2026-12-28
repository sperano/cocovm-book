# The GIME: CoCo 3 Graphics

Type `WIDTH 80` on a CoCo 3 and the screen changes character. The letters become narrower, the border disappears from the sides, and twice as much text fits on each line. This is not the old MC6847 being pushed beyond its specification. The CoCo 3 has no MC6847. Its custom Graphics Interrupt Memory Enhancement chip—the GIME—replaces the earlier machine's display generator, address multiplexer, memory controller, timer, and part of its interrupt logic.

Compatibility is only one face of the chip. In its native video modes the GIME fetches directly from physical RAM, draws text in 32, 40, 64, or 80 columns, and unpacks graphics from one to four bits per pixel. Sixteen palette registers choose colors. A vertical window places as many as 225 picture lines on a 240-line canvas. Horizontal and vertical offsets turn a larger memory surface into a scrolling viewport.

The most consequential change is less visible: CoCoVM paints a CoCo 3 field one scanline at a time. Most video registers remain live while the beam moves. A program can replace a palette entry or the border color halfway down the screen and get two colors in one field. A smaller group of values waits for the next field. That division—live now or latched later—is the difference between an ordinary framebuffer and the raster effects that give the GIME much of its personality.

By the end of this chapter, you can decode the GIME's native text and graphics modes, calculate a physical video address, follow the scroll counters across their 256-byte seam, and predict whether a register write changes the next scanline or the next field. You can also identify the model's explicit approximations: one invalid color encoding is mapped to its nearest useful behavior, and the troublesome 210-line setting is rendered as a centered window rather than as the real chip's failure mode.

## Eight Video Registers and Sixteen Colors

The GIME's primary control block begins at `$FF90`. Chapter 7, [*The Address Space: SAM and the GIME MMU*](ch07-the-address-space.md), covered INIT0, INIT1, the interrupt enables, and the MMU. Native video starts at `$FF98`. The eight bytes through `$FF9F` describe what to draw and where to fetch it. Sixteen palette registers live separately at `$FFB0` through `$FFBF`.

![The GIME video register map groups mode, geometry, address, scrolling, and palette controls.](images/fig-11-01-register-map.svg)
*Figure 11-1. The GIME video register map groups mode, geometry, address, scrolling, and palette controls.*

`$FF98`, VMODE, chooses the broad interpretation. BP selects graphics when set and high-resolution text when clear. BPI selects the alternate burst phase for composite colors. MOCH makes the composite output monochrome. H50 requests a 50 Hz field rate; CoCoVM records the bit, but the configured machine timing remains the source of field cadence. LPR, the low three bits, selects scanlines per character row.

The LPR table deserves caution. The implemented values for `%000` through `%110` are 1, 1, 2, 8, 9, 10, and 11 lines. `%111` is a hardware glitch that repeats one line indefinitely. CoCoVM represents that with an effectively unbounded row height, so only the first data row appears. This differs from the tidy 1, 2, 3, 8, 9, 10, and 12 table found in one written reference; comments in `gime.rs` record the emulator's choice as hardware-verified through MAME.

`$FF99`, VRES, packs three independent choices. LPF in bits 6–5 selects the active line count. HRES in bits 4–2 selects the number of bytes fetched for a graphics row, or the column family in text. CRES in bits 1–0 selects graphics color depth. In text mode CRES bit 0 instead enables an attribute byte after every character byte.

`$FF9A` is the border. Its low six bits are a color value, not an index into the sixteen palette registers. Changing palette register 0 therefore does not change a border programmed to color value 0. `$FF9B` selects a 512K video bank on machines with more than 512K of RAM. Its low nibble supplies physical address bits 19 and above; stock 128K and 512K configurations do not need it.

`$FF9C` is vertical scroll. Its low nibble seeds the scanline-within-row counter at the start of a native field. `$FF9D` and `$FF9E` form the 16-bit vertical offset. Multiply that value by eight to obtain the physical video base; the fetch bypasses the CPU MMU. `$FF9F` holds HVEN in bit 7 and a seven-bit horizontal offset. The offset is measured in pairs of bytes.

The video and timer registers read as zero in CoCoVM, matching their write-only hardware role. Palette registers do read back. That asymmetry is useful when debugging: code that verifies a VMODE write by reading `$FF98` is verifying open-bus luck on a real machine, not the setting.

The implementation condenses the geometry into short lookup tables:

```rust,ignore
/// Active display lines per field, indexed by the VRES LPF field.
///
/// LPF=%10 is documented as 210 lines (SEB Unravelled II); on real hardware it
/// is a glitched "infinite" count (MAME `update_geometry`) — 210 is the sane
/// approximation.
pub const LPF_LINES: [usize; 4] = [192, 200, 210, 225];

/// Lines per character row, indexed by the $FF98 LPR field. Hardware-verified
/// values from MAME `get_lines_per_row` (SEB's table says 1/2/3/8/9/10/12 but
/// the chip does 1/1/2/8/9/10/11; LPR=%111 repeats one glitched line forever,
/// approximated by a huge count so only the first row ever shows).
pub const LPR_LINES: [usize; 8] = [1, 1, 2, 8, 9, 10, 11, usize::MAX];

/// Text columns per row, indexed by the VRES HRES field (BP=0). HRES bit 1 is
/// ignored by the chip in text modes (MAME dispatches on $FF99 & $15), which
/// yields SEB's 32/40/32/40/64/80/64/80 table.
pub const TEXT_COLS: [usize; 8] = [32, 40, 32, 40, 64, 80, 64, 80];

/// Graphics bytes fetched per row, indexed by the VRES HRES field (BP=1).
pub const GFX_BYTES_PER_ROW: [usize; 8] = [16, 20, 32, 40, 64, 80, 128, 160];

/// Graphics bits per pixel, indexed by the VRES CRES field (BP=1): 2, 4, or 16
/// colours. CRES=%11 is undefined on the GIME; 4 bpp is the closest behaviour.
pub const GFX_BPP: [usize; 4] = [1, 2, 4, 4];
```
*Listing 11-1. Lookup tables preserve the GIME's irregular line, column, and packing choices (crates/coco-core/src/gime.rs, lines 117–140).*

These tables are deliberately not a single mode enum. Software can change LPF without changing HRES, or switch packing while leaving the address and row counters alone. The renderer keeps those controls independent because the chip does.

## Native Text and Its Attribute Byte

With BP clear, each data byte is a seven-bit character code for the GIME's internal 8-pixel-wide font. HRES yields 32, 40, 32, 40, 64, 80, 64, or 80 columns. Bit 1 of HRES is ignored in text modes, which accounts for each repeated pair. Values with an odd HRES index are *wide*: their active span fills all 640 canvas pixels. Even values occupy the centered 512-pixel span, leaving 64 pixels of border on each side.

The native image is scaled by an integer to fill that span. Forty columns make 320 font pixels and double each one across the 640-pixel canvas. Sixty-four columns make 512 pixels and need no scaling inside the non-wide span. Eighty columns make exactly 640 pixels. Thirty-two columns make 256 pixels and double them inside the 512-pixel span.

Without attributes, palette register 0 supplies the background and register 1 the foreground. With CRES bit 0 set, memory alternates character and attribute bytes. An 80-column line then consumes 160 bytes rather than 80. The attribute does not hold a six-bit color directly; it selects two of the sixteen palette registers.

![The native text attribute byte selects blink, underline, foreground palette 8–15, and background palette 0–7.](images/fig-11-02-text-attribute.svg)
*Figure 11-2. The native text attribute byte selects blink, underline, foreground palette 8–15, and background palette 0–7.*

Bit 7 requests blink, and bit 6 requests underline. Bits 5–3 select a foreground from registers 8–15. Bits 2–0 select a background from registers 0–7. During the hidden blink phase CoCoVM substitutes a space character, leaving the background visible. The GIME interval timer toggles the emulator's blink state each time it underflows.

Underline placement follows the programmed row height. It lands on scanline 7 of an eight-line row, scanline 8 of a nine- or ten-line row, and scanline 9 of an eleven-line row. Other row heights have no modeled underline position. Blink wins when both bits are set: a character in its blank phase does not leave an underline behind.

```rust,ignore
let bytes_per_char = if mode.attributes { 2 } else { 1 };
let underline = underline_line(mode.lines_per_row);
let native_w = mode.cols * CHAR_W;
let xscale = (active_w / native_w).max(1);

let mut x = 0;
for col in 0..mode.cols {
    let mut code = fetch(col * bytes_per_char);
    let (fg, bg, underlined) = if mode.attributes {
        let attr = fetch(col * bytes_per_char + 1);
        if attr & ATTR_BLINK != 0 && blink_on {
            code = BLANK_CHAR;
        }
        (
            palette[ATTR_FG_BASE + ((attr >> ATTR_FG_SHIFT) & ATTR_COLOR_MASK) as usize],
            palette[(attr & ATTR_COLOR_MASK) as usize],
            attr & ATTR_UNDERLINE != 0 && !(attr & ATTR_BLINK != 0 && blink_on),
        )
    } else {
        (palette[NO_ATTR_FG], palette[NO_ATTR_BG], false)
    };

    let glyph = &GIME_FONT[(code & CHAR_CODE_MASK) as usize];
    let row_bits = if line_in_row < GLYPH_ROWS {
        glyph[line_in_row]
    } else {
        0
    };
    let underline_here = underlined && Some(line_in_row) == underline;
```
*Listing 11-2. The text painter decodes an optional attribute byte before selecting a glyph row (crates/coco-core/src/gime_video.rs, lines 320–348).*

`WIDTH 80` demonstrates the complete route through real software. The CoCo 3 ROM clears INIT0's COCO bit, writes `$03` to VMODE for eight-line text, writes `$15` to VRES for 80 columns with attributes, and sets the vertical offset for physical address `$6C000`. CoCoVM's integration test boots the real ROM to the BASIC prompt and applies that register image. The test is not a visual imitation of `WIDTH 80`; it runs through the machine bus and the same renderer used by the frontend.

TODO(screenshot): Capture a CoCoVM `WIDTH 80` screen that uses at least three foreground colors, two background colors, blinking text, and underlined text; crop to the emulated 640 by 240 display as Figure 11-6.

## Native Graphics: Bytes First, Pixels Second

Set BP and VRES becomes a packed-pixel description. HRES selects 16, 20, 32, 40, 64, 80, 128, or 160 bytes per row. CRES normally selects one, two, or four bits per pixel: eight, four, or two pixels per byte. Multiply bytes per row by pixels per byte to get the logical width.

That arithmetic produces more combinations than software usually names. Figure 11-3 shows what CoCoVM decodes. The two widest rows have a special case at CRES `%00`: hardware does not guarantee a 1,024- or 1,280-pixel mode, and MAME aliases the combination to two bits per pixel. CoCoVM does the same, producing 512 or 640 pixels. CRES `%11` is undefined; the emulator uses four bits per pixel as the closest behavior and says so in the source.

![Each HRES and CRES pair determines bytes per row, bits per pixel, and logical width.](images/fig-11-03-graphics-matrix.svg)
*Figure 11-3. Each HRES and CRES pair determines bytes per row, bits per pixel, and logical width.*

Pixels are packed most significant first. At one bit per pixel, bit 7 selects palette register 0 or 1 for the leftmost sample. At two bits, bits 7–6 select registers 0–3. At four bits, the high nibble selects registers 0–15. The canvas scale is again integral. `HSCREEN 2`, for example, writes `$80` to VMODE and `$1E` to VRES: 160 bytes, four bits per pixel, and 320 logical pixels. Each logical pixel is doubled to fill the wide 640-pixel span.

HRES's low bit controls the horizontal span as well as participating in byte count. Odd settings are wide and use all 640 canvas pixels; even settings use 512 centered pixels. This is why 160-byte rows are wide while 128-byte rows are not. In a non-wide mode `$FF9A` remains visible in the 64-pixel strips. A wide mode has no side strips, though it can still show the border above and below the active vertical window.

LPR still participates in graphics. BASIC's HSCREEN setup chooses one line per row, so each memory row advances on each displayed scanline. A program can choose another LPR value and repeat a packed row vertically. CoCoVM uses the same row counter for text glyph rows and graphics repetition rather than inventing separate timing.

## Four Windows on a 240-Line Canvas

LPF selects 192, 200, 210, or 225 active lines. CoCoVM places each body within its fixed 640 by 240 canvas using top offsets of 25, 23, 15, and 8 rows. The 192- and 200-line windows leave 23 and 17 rows below them; the 210-line approximation is centered. Because an odd-height body cannot split the remaining lines evenly, the 225-line window leaves eight rows above and seven below.

![LPF places 192, 200, 210, or 225 active lines within the 240-line canvas.](images/fig-11-04-vertical-windows.svg)
*Figure 11-4. LPF places 192, 200, 210, or 225 active lines within the 240-line canvas.*

The `%10` choice needs a warning. Written descriptions call it 210 lines, but the real GIME's counter is glitched and can run as an effectively infinite count. CoCoVM chooses a centered 210-line approximation. Tests verify that its active rectangle begins at row 15 and has height 210. They verify the approximation, not the faulty silicon behavior.

LPF is live in the per-line renderer. Change it during a field and the test for whether the current canvas row belongs to the active body changes on the following scanline. This can expose or cover rows with the border. It does not restart the data-row counter or recenter already-painted pixels.

The field-rate bit H50 sits next door in VMODE but is not another vertical-window choice. The emulator's `VideoStandard` configuration establishes machine timing, scanline count, and field cadence. The GIME stores H50 for register fidelity; it does not dynamically rebuild the clock schedule when software flips that bit. The geometry and timing controls should therefore not be treated as synonyms.

## Physical Base, Smooth Scroll, and the Seam

Native scanout does not pass its addresses through the active CPU MMU task. The vertical offset registers form a 16-bit number, shift left three places, and address physical RAM. A value of `$D800`, for example, begins at physical `$6C000`. `$FF9B` can add a larger video-bank component on expanded machines.

Horizontal offset adds twice its low seven-bit value to every row fetch. An offset of 1 begins two bytes into the row; `$7F` begins 254 bytes in. Each byte lookup wraps its within-row offset modulo 256. The resulting boundary is the *seam*. A fetch window that crosses it returns to byte 0 of the same 256-byte memory row.

HVEN decides the distance to the next memory row, not whether the seam exists. With HVEN set, every row has a 256-byte pitch. Without it, the pitch is the number of bytes consumed by the current mode: 160 for 80-column attributed text or `HSCREEN 2`, 80 for un-attributed 80-column text or a particular graphics setting, and so on. The fetch itself still wraps within 256 bytes.

![The horizontal offset moves a fetch window in two-byte steps across a 256-byte seam, while HVEN fixes row pitch at 256 bytes.](images/fig-11-05-horizontal-seam.svg)
*Figure 11-5. The horizontal offset moves a fetch window in two-byte steps across a 256-byte seam, while HVEN fixes row pitch at 256 bytes.*

This distinction explains the “peculiar things” that appear when a program scrolls a wide display without arranging memory around the seam. Suppose a 160-byte row begins at offset 200. The renderer fetches bytes 200 through 255, wraps, and then fetches 0 through 103. With HVEN set, the following displayed row starts 256 bytes after the original base and applies the same window. With HVEN clear, the row base advances only 160 bytes before the offset is applied again.

Vertical scroll works at a finer scale. At field start, the low nibble of `$FF9C` seeds `line_in_row` when it is smaller than LPR. For eight-line text, a value of 2 starts with glyph scanline 2. After scanline 7, the counter wraps, the row base advances by the selected pitch, and the next character row starts at glyph line 0. Values greater than or equal to LPR are treated as zero.

The state latched at a field boundary is small and explicit:

```rust,ignore
impl FieldScan {
    /// Latch the per-field register group (MAME `new_frame`). Legacy fields
    /// seed from the SAM-compat page base with `line_in_row` 0.
    pub fn latch(g: &GIME, legacy: bool) -> Self {
        let vsc = (g.vertical_scroll & 0x0F) as usize;
        let lpr = g.lines_per_row();
        Self {
            legacy,
            row_base: if legacy {
                g.sam_display_base() as usize
            } else {
                g.video_base()
            },
            line_in_row: if legacy || vsc >= lpr { 0 } else { vsc },
        }
    }
}
```
*Listing 11-3. Field start latches the video base, legacy/native choice, and smooth-scroll seed (crates/coco-core/src/gime_video.rs, lines 139–155).*

The vertical offset therefore does not make a raster split. Write `$FF9D` or `$FF9E` halfway down the display and the rest of that field continues from the base already in `FieldScan`. The next field starts from the new address. Vertical scroll follows the same rule because it seeds a counter once; changing the seed does not rewrite a counter already in motion.

## The Register Clock: Field-Latched and Line-Live

At field start CoCoVM samples three decisions: INIT0's COCO bit, the native video base, and the smooth-scroll seed. Everything else needed to paint a native line is read from the live GIME state. That includes VMODE and VRES, the horizontal offset and HVEN, border color, and all sixteen palette values.

The distinction is easiest to see as a timeline. A palette write after scanline 99 cannot recolor pixels already stored for lines 0 through 99. When scanline 100 is painted, color resolution sees the new register value. Both colors coexist in the completed framebuffer. A border write behaves the same way. A VMODE write can make the top part graphics and the lower part text. The shared row pointer does not reset during that switch, so the lower renderer begins at whatever address and line phase the upper renderer reached.

```rust,ignore
/// Paint one canvas row of the canonical raster from the live GIME registers
/// plus the field-latched state in `scan`, advancing `scan` on body rows.
pub fn paint_scanline(
    g: &GIME,
    ram: &[u8],
    scan: &mut FieldScan,
    blink_on: bool,
    row: usize,
    fb: &mut [u8],
) {
    debug_assert!(row < CANVAS_H);
    let (palette, border) = resolve_colors(g);
    let row_px = &mut fb[row * CANVAS_W * BYTES_PER_PIXEL..][..CANVAS_W * BYTES_PER_PIXEL];

    if !in_active_rows(g, row) {
        fill(row_px, border);
        return;
    }

    let (x0, active_w) = paint_side_borders(g, row_px, border);
    let active = &mut row_px[x0 * BYTES_PER_PIXEL..][..active_w * BYTES_PER_PIXEL];

    // Per-line live fetch parameters ($FF9F offset).
    let x_offset = (g.horizontal_offset & hoff::X_MASK) as usize * 2;
    let row_bytes = paint_body_row(
        g,
        ram,
        scan.row_base,
        x_offset,
        &palette,
        blink_on,
        scan.line_in_row,
        active_w,
        active,
    );

    advance_scan(scan, g, row_bytes);
}
```
*Listing 11-4. Each scanline resolves the live palette, border, geometry, mode, and horizontal offset around the field-latched scan state (crates/coco-core/src/gime_video.rs, lines 270–307).*

This design rejects a common shortcut: rendering the whole field from one register snapshot after CPU execution reaches vertical sync. That shortcut produces ordinary BASIC screens but erases raster splits. CoCoVM instead paints as the machine crosses each scanline boundary, preserving the order between CPU writes and display work. Chapter 8, [*Keeping Time*](ch08-keeping-time.md), follows the clock and interrupt path that determines those boundaries.

The COCO bit is field-latched because it selects two different pipelines. A field that begins in compatibility mode finishes through the legacy renderer even if software clears COCO halfway down. The next field uses the native path. The reverse transition waits as well. CoCoVM's integration test changes the bit, runs the current field, and then runs another before asserting the switch.

## Six Bits, Two Signal Paths

Each palette register and the border register hold a six-bit GIME color value. On an RGB monitor the bits are `RGBrgb`: the capital letters are the high bit of red, green, and blue, and the lowercase letters are the corresponding low bits. Each two-bit channel expands from 0 through 3 to `$00`, `$55`, `$AA`, or `$FF`. Value `$12`, for example, becomes full green in the emulator's RGB path.

Composite output cannot be calculated by unpacking those bits as independent channels. CoCoVM uses a 64-entry table of colors measured from real hardware and carried through MAME. BPI chooses a second 64-entry table with the burst phase inverted. MOCH averages the resolved red, green, and blue channels to produce grey. BPI and MOCH therefore affect composite output only. The RGB path ignores both, as a real RGB monitor ignores the composite encoder.

```rust,ignore
impl GIME {
    /// Convert a 6-bit GIME palette value to RGBA. Format is `RGBrgb` (two
    /// bits/channel); each channel scales `0..3` to `0..0xFF` using `×0x55`.
    pub fn rgb_color(value: u8) -> [u8; 4] {
        let chan = |hi_bit: u8, lo_bit: u8| {
            let v = ((value >> hi_bit) & 1) << 1 | ((value >> lo_bit) & 1);
            v * 0x55
        };
        [chan(5, 2), chan(4, 1), chan(3, 0), 0xFF]
    }

    /// Resolve a 6-bit GIME palette value to RGBA through `self.monitor`: RGB
    /// mode is [`Self::rgb_color`]; composite picks a BPI-selected table, greyed if MOCH is set.
    pub fn color(&self, value: u8) -> [u8; 4] {
        match self.monitor {
            MonitorType::RGB => Self::rgb_color(value),
            MonitorType::Composite => {
                let table = if self.vmode & vmode::BPI != 0 {
                    &COMPOSITE_PALETTE_180
                } else {
                    &COMPOSITE_PALETTE
                };
                let [r, g, b, a] = unpack_rgb(table[value as usize & 0x3F]);
                if self.vmode & vmode::MOCH != 0 {
                    let avg = ((r as u16 + g as u16 + b as u16) / 3) as u8;
                    [avg, avg, avg, a]
                } else {
                    [r, g, b, a]
                }
            }
        }
    }
}
```
*Listing 11-5. Monitor choice selects direct RGBrgb decoding or a measured, BPI-sensitive composite table, with MOCH applied last (crates/coco-core/src/gime/palette.rs, lines 52–84).*

The monitor is an emulator configuration, not another GIME register. Real hardware drives both outputs, and the attached cable decides which signal reaches the display. Keeping monitor type outside the register set prevents software from changing a physical connection by writing an invented bit.

TODO(screenshot): Capture an `HSCREEN 2` picture in CoCoVM with a single mid-field palette-register change that produces a clear horizontal color split; crop to the emulated 640 by 240 display as Figure 11-7.

## The Compatible Face

Set INIT0 COCO and the GIME presents a CoCo 1/2-compatible video system. The SAM strobe addresses remain available beneath it: writes to `$FFC0` through `$FFC5` select the legacy V bits, and `$FFC6` through `$FFD3` select the display page. PIA1 still supplies the MC6847-style GM and CSS controls. Chapter 10, [*The MC6847 VDG*](ch10-the-mc6847-vdg.md), describes their byte formats and color sets.

The resemblance is behavioral rather than physical. A CoCo 3 has neither an MC6883 nor an MC6847. The GIME uses its own character generator and its own row model. At field start, compatibility mode seeds the row base from the SAM page and forces the line-within-row counter to zero. The V bits choose legacy graphics row cadence. PIA1 chooses horizontal decode and color interpretation.

Compatibility mode also resolves colors through the GIME palette registers. This is why a CoCo 3 can alter colors in an old-style screen that were fixed on a CoCo 1 or CoCo 2. The compatible text generator follows the later T1-style lowercase selection rule but uses the GIME's own font. Chapter 10 compares the three font sources and their observable glyph differences.

The COCO choice waits for the next field, but live compatibility controls can still change between lines once that path is active. The GIME supplies the timing and palette around the legacy interpretation. This mixture is exactly why CoCoVM does not model compatibility as “pretend the machine is a CoCo 2.” It retains the CoCo 3 bus, GIME memory, palette, and scanline schedule.

## Proving a Moving Picture

The deterministic renderer tests begin below the ROM. `tests/render_gime.rs` constructs a GIME state and physical RAM, renders a field, and compares exact RGBA pixels. It checks all four text widths, attributed foreground and background selection, blink phases, underline placement, one-, two-, and four-bit graphics, side borders, horizontal offset, 256-byte wrapping, smooth-scroll seeding, and the 225-line window. The tests assert precise positions and colors rather than merely checking that output exists.

`tests/active_rect.rs` checks the same geometry through the public `Machine::active_rect` view used by frontend pointer mapping. Native 80-column text spans x=0 through 639, while 64-column text spans x=64 through 575. LPF `%11` begins at row 8 and covers 225 lines. LPF `%10` begins at row 15 and documents that the result is an approximation.

The raster contract has its own integration suite. `tests/scanline_split.rs` advances a machine to a chosen line, changes a register, finishes the field, and probes pixels on both sides of the boundary. A palette change affects the split line onward. A border change separates the top and bottom borders. A vertical-base change leaves the current field alone and appears in the next one. A mode change turns graphics above the split into attributed text below it.

One test removes the harness from the critical path. A small hand-assembled ROM programs the GIME timer for the horizontal-sync clock, enables its FIRQ source, and waits. The FIRQ handler changes `$FF9A`. The completed border contains exactly one old-to-new transition near the programmed scanline. That verifies CPU execution, timer ticks, interrupt delivery, register I/O, and per-line painting together.

Finally, `tests/gime_modes.rs` boots the real CoCo 3 ROM. It applies the ROM's own register images for `WIDTH 80` and `HSCREEN 2`, verifies the stable 640 by 240 framebuffer, and switches back to compatible mode. This test requires the copyrighted ROM as an external test asset; the book repository contains neither its bytes nor an excerpt.

The remaining uncertainty is stated with the behavior it affects. LPF `%10` is not real-chip accurate. CRES `%11` is undefined and treated as four bits per pixel. CRES `%00` with 128- or 160-byte rows aliases to two bits per pixel rather than promising impossible widths. H50 is stored but does not dynamically change configured machine timing. These limits keep an implementation choice from becoming a hardware claim.

The `demo_frames` harness can save headless frames for comparison with MAME reference pictures. That comparison is valuable for whole-screen geometry and color, but a screenshot alone cannot establish scanline timing. The split tests do: they identify the exact row above and below a write and distinguish a live register from a field latch.

The 80-column screen from the opening is now a sequence of decisions. INIT0 selects the native pipeline for a field. VMODE chooses text and an eight-line row. VRES chooses 80 columns, attributes, and a 192-line window. The vertical offset becomes a physical address; each character and attribute pair selects a glyph and two palette entries; the renderer paints one line and advances its shared row counter.

Graphics changes the decoder, not the structure. HRES chooses bytes, CRES chooses packing, and the same address and scanline machinery feeds the result. Because palette, mode, border, and offset remain live, software can bend that structure while the field is being drawn. The next chapter follows the pixels after the GIME, through composite encoding, artifact color, and the display that turns samples into a television picture.
