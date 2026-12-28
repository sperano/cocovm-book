# Through a Television: Composite Video, Artifacts, and Presentation

Draw alternating black and white columns in `PMODE 4`, send the CoCo's output through an NTSC television, and the stripes can become blue and orange. Reset a CoCo 1 or CoCo 2 and the colors may trade places. Nothing in the 6,144-byte bitmap says blue, orange, or even color. The program writes one bit per pixel; the television finds color in the timing of those bits.

That transformation crosses three boundaries. The machine turns digital samples into a composite signal. A display interprets the signal and lends it some of its own character. The desktop application then presents a rectangular texture on a modern square-pixel screen. CoCoVM models the observable result at each boundary rather than synthesizing and sampling a complete analog waveform.

By the end of this chapter, you can explain why a two-color RG6 pattern produces artifact color, follow CoCoVM's six-pixel decoder, and distinguish the CoCo 1/2 phase lottery from the CoCo 3's BPI control. You can also trace a rendered field through monitor or television processing, aspect correction, overscan, and the cache that prevents an unchanged picture from becoming another texture upload.

## One Wire, Two Kinds of Information

An RGB connection carries red, green, and blue separately. Composite video has one signal, so brightness and color must share it. The *luminance* component, usually shortened to luma, describes the monochrome picture. A black-and-white receiver can stop there. The *chrominance* component, or chroma, rides on a 3.58 MHz color subcarrier. Its phase relative to a reference identifies hue, and its amplitude carries saturation.

The receiver needs a phase reference for every line. Shortly before active picture data, the source sends a small run of the subcarrier called the *color burst*. The television locks to that burst, then compares the phase of chroma during the picture with it. Figure 12-1 separates those ideas. It is a conceptual drawing, not a voltage trace emitted by CoCoVM.

![A composite scanline carries a luma shape and phase-bearing chroma after a color-burst reference.](images/fig-12-01-composite-scanline.svg)
*Figure 12-1. A composite scanline carries a luma shape and phase-bearing chroma after a color-burst reference.*

This arrangement preserves compatibility. A monochrome set averages away the fast chroma variation and keeps the brightness. A color set separates the lower-frequency luma from the subcarrier neighborhood, then reconstructs color with the burst as its clock. The separation is imperfect, especially for a sharply changing computer picture. A repeating brightness pattern near the subcarrier frequency can enter the chroma path and be interpreted as color. That mistake is *artifact color*.

RG6 is particularly good at provoking it. As [Chapter 10, *The MC6847 VDG*](ch10-the-mc6847-vdg.md) established, RG6 is a 256 by 192, one-bit mode. Its dot clock is about twice the NTSC color-subcarrier frequency. Alternating dark and light dots therefore repeat once per subcarrier cycle. Starting the pattern with a zero or a one shifts it by half a cycle, which the receiver reads as a complementary hue. Runs and edges create intermediate mixtures because a television filters a neighborhood, not one isolated dot.

![Alternating one-bit RG6 pixels form a subcarrier-frequency pattern whose phase determines complementary artifact colors.](images/fig-12-02-artifact-pixel-pairs.svg)
*Figure 12-2. Alternating one-bit RG6 pixels form a subcarrier-frequency pattern whose phase determines complementary artifact colors.*

Programs use this behavior intentionally. A bitmap can arrange adjacent bits to produce apparent colors unavailable in the VDG's fixed two-color palette. The result depends on the signal path: a digital or RGB view exposes the stripes, while an NTSC composite path supplies the color interpretation. It also depends on phase. A picture designed for one phase can show its blue and orange areas reversed on the other.

CoCoVM does not calculate a voltage for every fraction of a color-carrier cycle, pass it through an analog filter, and demodulate it. The core already has the RGBA colors it needs for a host framebuffer. It uses a decoder ported from MAME that reproduces the useful visible consequence: patterns of RG6 bits select colors from a derived sixteen-color set.

## Six Pixels Decide Two

The decoder works on one packed RG6 scanline at a time. It constructs sixteen colors from the two base colors selected by CSS, then visits the line in two-pixel pairs. For each pair it reads six logical pixels: the pair itself, the preceding two, and the following two. Those six bits form a value from 0 through 63. A correction table has two entries for each value, one for the even output pixel and one for the odd one.

```rust,ignore
for pair_x in (0..RG6_PIXELS_PER_LINE).step_by(PIXELS_PER_PAIR) {
    let key = neighborhood_key(row_data, edges, pair_x);
    let correction_start = usize::from(key) * PIXELS_PER_PAIR;
    for pair_offset in 0..PIXELS_PER_PAIR {
        let color_index = usize::from(ARTIFACT_CORRECTION[correction_start + pair_offset]);
        let output_x = pair_x + pair_offset;
        paint_scaled_pixel(out, output_x, xscale, self.colors[color_index]);
    }
}
```
*Listing 12-1. Each RG6 pair uses a six-pixel key to select two corrected colors (crates/coco-core/src/video/artifact.rs, lines 102–110).*

The table distinguishes more than perfect stripes. Solid zeros and solid ones stay at the two base colors. An isolated transition receives a different pair of blended colors from a long alternating run. The decoder also accepts two pixels beyond each end of the active line. The renderer derives those *halo* pixels from the border, matching the reference algorithm's ability to see the already-painted surroundings.

```rust,ignore
fn neighborhood_key(
    row_data: &[u8; RG6_BYTES_PER_LINE],
    edges: RG6ArtifactEdges,
    pair_x: usize,
) -> u8 {
    let mut key = 0;
    let first_x = pair_x as isize - LEFT_HALO_PIXELS;
    for offset in 0..NEIGHBORHOOD_PIXELS {
        key <<= 1;
        key |= u8::from(logical_pixel(row_data, edges, first_x + offset as isize));
    }
    key
}
```
*Listing 12-2. The lookup key includes two pixels on either side of the output pair (crates/coco-core/src/video/artifact.rs, lines 138–150).*

The sixteen colors are not a universal NTSC palette. Slots 0 and 15 are the two resolved RG6 base colors. The fourteen interior slots blend those bases with per-channel factors from MAME's MC6847 artifacter. When CSS changes the high base color from green to buff, the blends change with it. `NOTICE.md` identifies the MAME source, copyright, and BSD-3-Clause license for both the factors and the correction table.

Phase changes which factor belongs to each interior slot. The code expresses the entire swap with one operation:

```rust,ignore
impl RG6ArtifactPhase {
    fn factor_index(self, index: usize) -> usize {
        match self {
            Self::Standard => index ^ 1,
            Self::Reverse => index,
        }
    }
}
```
*Listing 12-3. Standard phase exchanges each adjacent pair of blend factors; reverse phase leaves their order intact (crates/coco-core/src/video/artifact.rs, lines 114–121).*

This is a result-oriented model. It preserves solid fields, colored edges, the complementary hues of alternating columns, and the phase swap. It does not claim to be an analog circuit simulation. That distinction matters when adjusting it: a prettier blur is not evidence that a different correction entry is more faithful.

The decoder is gated by the machine around it. On a CoCo 1 or CoCo 2, CoCoVM enables artifacting only for NTSC RG6 with CSS set. The source notes the electrical reason: the external MC1372 burst circuit requires both the RG6 GM0 line and CSS high. With CSS clear, the fixed black-and-green output remains. On a CoCo 3, compatibility-mode RG6 artifacts only on the NTSC composite path. An RGB monitor continues to show the original one-bit columns.

TODO(screenshot): Capture the same RG6 artifact test picture in CoCoVM on an RGB monitor, a composite monitor, and a color TV, using the same phase and labeling each view; crop the three emulated displays and place them side by side as Figure 12-4.

## The Phase Lottery

The CoCo 1 and CoCo 2 do not give software a phase-control register. At reset, the relationship between the pixel pattern and the color burst can settle in either of two states. The selected state remains stable until another reset, but a new reset may exchange the apparent colors. Games that use artifacting commonly tolerate the lottery or provide a way to swap their color interpretation.

CoCoVM gives each VM an `ArtifactPhaseState`. It contains the selected phase and the state of a small deterministic generator. Construction selects once; every CoCo 1/2 reset advances the generator and chooses from its low bit. Other machine variants leave the current selection alone.

```rust,ignore
#[derive(Serialize, Deserialize)]
pub(super) struct ArtifactPhaseState {
    selected: RG6ArtifactPhase,
    random_state: u64,
}

impl ArtifactPhaseState {
    pub(super) fn new(seed: u64, variant: MachineVariant) -> Self {
        let mut state = Self {
            selected: RG6ArtifactPhase::Standard,
            random_state: seed,
        };
        state.select_for_reset(variant);
        state
    }

    // ...

    pub(super) fn select_for_reset(&mut self, variant: MachineVariant) {
        if matches!(variant, MachineVariant::Coco1 | MachineVariant::Coco2) {
            self.selected = if self.next_random() & 1 == 0 {
                RG6ArtifactPhase::Standard
            } else {
                RG6ArtifactPhase::Reverse
            };
        }
    }

    // ...
}
```
*Listing 12-4. Reset advances the CoCo 1/2 artifact-phase sequence, and serialization carries both the result and its future sequence (crates/coco-core/src/machine/artifact_phase.rs, lines 17–54, excerpted).*

Serializing both fields is important. A snapshot must restore the visible colors now, and the next reset after restoration must make the same choice it would have made without the interruption. Saving only `selected` would make the current picture correct while allowing the future sequence to diverge. The test suite serializes a seeded machine, restores it, and compares both the immediate phase and a series of later reset choices.

The CoCo 3 replaces this accident with a bit. In compatible RG6 mode, VMODE's BPI bit selects standard or reverse burst phase on the composite path. BPI is live per scanline in CoCoVM, so changing it while the beam moves can change artifact interpretation below that line. It does nothing to RGB output. This is the same signal-path boundary [Chapter 11, *The GIME*](ch11-the-gime.md) met when it introduced VMODE.

TODO(screenshot): Capture one RG6 artifact test picture in both phases side by side as Figure 12-5. Label whether the phase comes from CoCo 1/2 reset selection or the CoCo 3 BPI bit, and keep every other display setting identical.

## Sixty-Four Composite Colors

Artifact decoding solves one specific problem: the MC6847-compatible RG6 bit pattern. The CoCo 3's native palette has a separate composite problem. A six-bit GIME color value sent to an RGB monitor is easy to decode as two bits each of red, green, and blue. The same value sent through the composite encoder does not preserve three independent channels.

CoCoVM therefore carries two 64-entry composite tables, one for BPI clear and one for BPI set. The tables are verbatim from MAME's `get_composite_color`; comments there describe them as measured from hardware. There is no formula in CoCoVM that turns `RGBrgb` bits into the composite result. `NOTICE.md` records the palette's MAME provenance separately from the MC6847 artifact decoder.

BPI chooses between the tables. MOCH then makes composite output monochrome. In the pinned implementation, MOCH averages the selected table entry's red, green, and blue bytes. RGB output ignores both BPI and MOCH. Tests anchor all four behaviors: known grey entries, a hue that changes under BPI, a MOCH result, and an RGB value unchanged when both bits are set.

The two mechanisms should not be blended into one story. The RG6 decoder examines neighboring one-bit pixels and derives a sixteen-slot palette from two base colors. The GIME native composite path indexes a measured 64-entry table with one six-bit value. Both depend on phase, but they begin with different data and use different evidence.

## A Type for the Other End of the Cable

Once the core has resolved a framebuffer, the frontend still needs to know what the user is watching. A composite monitor and a color television receive related signals but should not look identical. A black-and-white television adds another interpretation. An RGB monitor bypasses composite color entirely.

CoCoVM represents those choices as a sum type:

```rust,ignore
/// A television's rendition of the RF signal: as-is, or collapsed to the
/// luma a black & white set recovers ([`luma`]).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum TV {
    Color,
    BW,
}

/// The display device on the other end of the video cable. A UI-level
/// preference: the core's own
/// [`MonitorType`] stays a plain RGB/composite signal-path choice, and save
/// states never carry this.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Display {
    /// A monitor on the CoCo 3's RGB or composite port, or a composite
    /// monitor on a CoCo 1/2's video-output mod. RGB on a CoCo 1/2 is
    /// invalid — [`Self::to_monitor`] passes it through so
    /// `MachineConfig::validate` rejects it with the real reason.
    Monitor(MonitorType),
    /// A TV on the RF output — every machine has one of those.
    TV(TV),
}

/// Every choice, in the order shown by the display menu and detail form.
const ALL: [Display; 4] = [
    Display::Monitor(MonitorType::RGB),
    Display::Monitor(MonitorType::Composite),
    Display::TV(TV::Color),
    Display::TV(TV::BW),
];
```
*Listing 12-5. `Display` separates the machine's signal path from the device that presents it (crates/coco-egui/src/display.rs, lines 24–53).*

The nesting rules out nonsensical combinations. `TV` cannot contain `MonitorType::RGB`; a television always follows the composite path. A CoCo 3 offers all four choices. A CoCo 1 or CoCo 2 offers a composite monitor, a color television, or a black-and-white television, but not RGB. The composite-monitor option for those machines assumes the common modification that taps video ahead of the RF modulator; the UI says so.

![The display type permits four CoCo 3 paths and three CoCo 1/2 paths while routing every television through composite.](images/fig-12-03-display-paths.svg)
*Figure 12-3. The display type permits four CoCo 3 paths and three CoCo 1/2 paths while routing every television through composite.*

`Display` is a UI preference, not emulated GIME state. For a CoCo 3 it maps a television to the core's composite monitor setting, because that determines how six-bit palette values resolve. For a CoCo 1/2 the core needs no GIME monitor selection. The frontend retains the actual display choice so it can apply television processing after the core renders.

This division also keeps saved machine state honest. A snapshot contains the phase state that changes the machine's output. It does not pretend that moving a cable or replacing a television is an emulated register write.

## Building a Television Picture

Monitors borrow the core framebuffer unchanged. Televisions pass it through a retained `Processor`. The order is deliberate: optional black-and-white conversion, horizontal blur, luminance noise, then scanline expansion.

```rust,ignore
let height = src.len() / (width * PX);
let Display::TV(tv) = display else {
    return Frame {
        pixels: src,
        width,
        height,
    };
};
// B&W collapses to luma first; blurring a grey keeps it grey either way.
let input = match tv {
    TV::Color => src,
    TV::BW => {
        collapse_to_luma(src, &mut self.output);
        &self.output
    }
};
blur_rows(width, input, &mut self.signal);
if settings.noise_pct > 0 {
    noise_rows(settings.noise_pct, seed, &mut self.signal);
}
let (pixels, height) = if settings.scanline_pct == 0 {
    (self.signal.as_slice(), height)
} else {
    expand_scanlines(settings.scanline_pct, width, &self.signal, &mut self.output);
    (self.output.as_slice(), height * SCANLINE_ROWS)
};
```
*Listing 12-6. Only televisions take the luma, blur, noise, and scanline path (crates/coco-egui/src/display.rs, lines 329–354).*

For a black-and-white set, `collapse_to_luma` does more than average three bytes. It uses Rec. 601 weights: red contributes 0.299, green 0.587, and blue 0.114. The code first converts gamma-encoded channel values to approximate linear light, applies those weights, then encodes the result again. Lookup tables keep exponentiation out of the per-pixel path. This makes a saturated green appropriately brighter than saturated blue instead of treating them as equal.

The blur is a horizontal three-tap filter with weights 1, 2, and 1. It never mixes rows. That matches the effect being suggested: limited signal bandwidth along a scanline, not an out-of-focus two-dimensional image. Pixels at either end clamp to the edge.

Noise adds the same signed offset to red, green, and blue, so it perturbs luminance without inventing colored speckles. A xorshift generator produces a reproducible picture from a seed. The presentation layer changes that seed at 60 Hz, independent of host repaint frequency. If the application stalls, it computes the seed from elapsed intervals and skips missed noise states rather than replaying them slowly.

Scanlines require new rows. The 240-row source already consists of scanlines; darkening alternating source rows would erase half of the picture. Instead, the processor emits every source row at full brightness, followed by a dimmed copy. With scanline strength zero, this pass is skipped and height remains 240. At the default strength, each dark copy retains 65 percent of the source row's linear-light brightness. The resulting texture is 640 by 480.

Overscan is different because it does not change texture pixels. A television exposes a centered rectangle of the texture coordinates. The default removes 5 percent from every edge, showing the middle 90 percent in each dimension. Setting overscan to zero exposes the complete blanking-to-blanking canvas. Monitors always expose it. Because the crop lives in texture coordinates, moving a window or changing overscan does not require the processor to rebuild the image.

These effects are presentation choices, not a claim that every television has the same transfer curve, bandwidth, noise level, or visible area. The settings are adjustable because real sets and signal paths differ. What stays fixed is the architecture: the core resolves machine video, and the display stage changes how that resolved picture is viewed.

## Tall Pixels in a 4:3 Window

The core's canonical canvas is 640 by 240. Its pixels are not intended to be square. When displayed as 4:3, every row occupies twice its stored height: a raw 640:240 image has an 8:3 ratio, and stretching 240 rows to 480 produces 4:3. The frontend fits the largest 4:3 rectangle inside the available panel and centers it, leaving bars on whichever pair of edges has extra room.

This rule is independent of the active video mode. A 256-dot VDG row has already been doubled horizontally into the 512-pixel active span, with borders filling the remainder. A 640-pixel GIME mode uses the full width. Both arrive as the same 640 by 240 canvas, so the frontend needs no mode-specific aspect calculation.

Texture sampling reflects the display choice. Monitors use nearest-neighbor sampling, keeping digital pixel boundaries crisp as the window scales. Televisions use linear sampling, softening those boundaries. The scanline pass may double the texture height, but the drawing rectangle remains 4:3. Texture dimensions describe stored samples; the rectangle describes the physical shape viewers expect.

The screenshot API makes the distinction explicit. A raw capture can preserve 640 by 240 for pixel inspection. Its default aspect-corrected result repeats rows to make 640 by 480 before any requested size reduction. That is why a screenshot meant to show appearance should be aspect corrected, while a test that probes exact framebuffer coordinates should use the raw canvas.

## Upload Only When the Picture Changes

An emulator can repaint its user interface without changing the emulated picture. A paused VM, a menu animation, or a pointer move may ask egui for another frame. Converting the same RGBA bytes again and enqueuing another GPU texture would spend CPU time and memory bandwidth without changing a pixel.

`Presentation` caches two things. A key records every input that can alter processed texture pixels: display type, scanline setting, noise setting and current seed, and source width. A byte-for-byte copy records the last source framebuffer. `prepare` returns no image when both still match.

```rust,ignore
pub(super) fn prepare(
    &mut self,
    display: Display,
    settings: TVSettings,
    width: usize,
    src: &[u8],
    now: Instant,
) -> Option<eframe::egui::ColorImage> {
    let key = self.key(display, settings, width, now);
    let pixels_changed = self.source != src;
    if self.key == Some(key) && !pixels_changed {
        return None;
    }
    if pixels_changed {
        self.source.clear();
        self.source.extend_from_slice(src);
    }
    self.key = Some(key);
    let _conversion = crate::perf::span(crate::perf::Stage::DisplayConversion);
    let frame = self
        .processor
        .process(display, settings, key.seed, width, src);
    Some(eframe::egui::ColorImage::from_rgba_unmultiplied(
        [frame.width, frame.height],
        frame.pixels,
    ))
}
```
*Listing 12-7. An equal key and equal source bytes skip conversion and texture upload (crates/coco-egui/src/app/presentation.rs, lines 56–82).*

The key intentionally omits window geometry and overscan. Geometry changes only where egui draws the existing texture. Overscan changes only its UV rectangle. Neither changes the stored image. Monitor presentations also normalize television-only settings to zero, so moving a TV noise slider cannot invalidate a monitor texture.

Noise is the planned exception to a motionless source. At each 60 Hz boundary the seed changes, the key misses, and the television picture is processed and uploaded again. Incidental host repaints within the interval hit the cache. With noise disabled, an unchanged paused or suspended picture can remain a cache hit indefinitely.

The optimization has a lifecycle escape hatch. If the GPU texture disappears, the application invalidates the presentation key and rebuilds it once even when source bytes match. The cache therefore avoids redundant conversion and enqueue work; it does not assume a texture can never be dropped.

## Tests at Every Boundary

The artifact tests begin with exact colors. `video/artifact_test.rs` compares all sixteen CSS-clear colors with the fixed MAME-derived values. Alternating `$55` and `$AA` scanlines produce complementary colors; reverse phase exchanges them. All-zero and all-one rows remain at their base colors. Separate checks cover halo pixels and doubled output.

Machine tests exercise the gates around that decoder. A CoCo 1/2 seeded reset sequence reaches both phases. A snapshot round trip preserves the selected phase and later sequence. Render tests verify that CSS-clear CoCo 1/2 RG6 stays in its fixed palette, CSS-set RG6 artifacts, and the CoCo 3's BPI bit swaps compatible-mode artifact colors only on the composite path.

`crates/coco-core/tests/composite.rs` anchors the GIME table independently. It checks measured grey entries, a hue under both BPI tables, MOCH's exact grey, and RGB's immunity to both bits. It also renders text through the composite path and probes the resulting pixel, proving that the table is used by scanout rather than existing as an isolated utility.

Frontend tests then cover the display. They assert exact luma values, horizontal-only blur, noise bounds and repeatability, bright/dim row pairs, monitor identity, black-and-white output, filtering choice, and UV crop. Presentation tests prove that an equal framebuffer in a different allocation remains a cache hit, one changed byte produces one new image, noise changes only at interval boundaries, and overscan does not rebuild pixels. Integration tests observe actual egui texture deltas, including the required rebuild after a texture is dropped.

The remaining boundary is deliberate. These tests verify CoCoVM's MAME-derived decoder and measured palette tables, not a continuous NTSC circuit model. The screenshots left in this chapter compare the visible paths, but they cannot establish voltage timing or analog fidelity. They show what this implementation promises: stable phase behavior, reproducible decoding, explicit display choices, and presentation work only when its inputs require it.

The striped bitmap from the opening now has a complete route. RG6 supplies alternating one-bit samples. The composite path reads a six-pixel neighborhood and chooses blended colors in one of two phases. The selected display may preserve those pixels, collapse them to luma, blur them, add noise, expand scanlines, and crop their edges. The frontend stretches the canonical raster to 4:3 and uploads a new texture only when pixels or pixel-producing settings change.

That route is longer than “draw the framebuffer,” because a Color Computer picture was never only a framebuffer. Part V turns from the television to another analog boundary: the voltages, switches, and timed samples that become sound.
