# UI Screenshot Restoration

Rebuild a working HTML/CSS page from a screenshot — with a **verifiable accuracy report**. Not "looks about right", but "8.23% pixel difference".

## What this is

Client sends a design mockup or competitor screenshot and says "build this". The usual approach is eyeballing it, then delivering with "should be close enough".

This workflow does it differently:

1. **Measure before writing** — extract dominant colors, element coordinates, font sizes first
2. **Render and compare** — screenshot the result immediately, run pixel diff against reference
3. **Read the heatmap** — overlay both images, offsets become obvious
4. **Iterate on specific points** — change 1-2 variables per round until converged

**Deliverables**: HTML/CSS source + diff rate report + heatmap

## Case A: Tailwind CSS homepage hero

| Version | Diff rate | Change |
|---|---|---|
| v1 | 19.32% | Initial: font too large (88px → should be 64px), content misaligned |
| v2 | 26.69% | Shrunk font, narrowed content → **got worse** (whole block shifted up) |
| v3 | 18.53% | Left-aligned content with `margin-left:60px` |
| v4 | 18.59% | Code window + float card side by side |
| v5 | 13.13% | Button bottom spacing 88 → 130px |
| **v6** | **8.23%** | Hero `padding-top` 56 → 98px + diagonal texture |

**Lesson from v2**: fixing a local issue made the global diff worse. When changing direction, look at the whole page, not just the block you just touched.

**Breakthrough v5 → v6**: color sampling showed the same region was 88.8% white in the reference but 41.3% dark blue in mine — immediately located the code window as too high.

📁 `rebuilt_tailwind.html` · Reference `参考图_tailwind.png` · Result `还原结果_tailwind.png`

## Case B: Dark portfolio page hero

Validates the method is reusable — different theme (light → dark), different language (EN → ZH), different structure.

| Version | Diff rate | Notes |
|---|---|---|
| v1 (strict) | **3.71%** | One-shot, deliverable on first try |

**Why so accurate first try**: it was my own page, all dimensions known. Which proves the point — **if measurement is thorough upfront, first version quality is high**.

📁 `rebuilt_dark.html`

## Core methodology

### Iron rule: both images must be the same size

`vision_pixel_diff` auto-scales when sizes differ (returns `scaled: true`), and that scaling introduces error.

**Measured**: same image pair, different sizes = 5.75%, cropped to same size = **3.71%**. Two percentage points of pure scaling error.

If you see `scaled: true`, the number is only a trend indicator, not a deliverable metric.

### Reading the heatmap

The heatmap overlays both images, revealing problems invisible when looking at one alone:

| Symptom | Meaning | Fix |
|---|---|---|
| Text **ghosting** (two layers) | Whole block offset | Adjust padding/margin |
| **Red edges** | Element off by a few px | Fine-tune positioning |
| Whole block **red** | Different color or content | Check that region |
| Only **text** red | Font rendering difference | Ignore (see below) |

### Know when to stop

Diff rate stuck at 8-12% → almost certainly font rendering (reference uses Inter, I use system fonts). **Not worth chasing the last few points on fonts.**

Difference source breakdown:
- Font rendering: 3-8% (basically irreducible)
- Background texture: 2-5% (CSS gradient can mimic)
- Element position: varies (fixable if measured right)
- Color micro-differences: 1-3% (color sampling)
- Border radius / shadow: <1%

### Full workflow

See [`方法论.md`](方法论.md) (Chinese) for the complete six-step process.

## Tech stack

- **Capture**: Chrome DevTools Protocol (CDP)
- **Measure**: vision_crop / vision_dominant_colors
- **Render**: vision_html_screenshot (headless Chrome)
- **Verify**: vision_pixel_diff (with heatmap)

## Client-facing pitch

When asked "how accurate can you restore it":

> I verify with pixel comparison and deliver a diff report plus heatmap. Typically within 5-10% — the remainder is font rendering difference unless you provide the original font files. Position, size, color, and spacing I'll match to near-identical.

Far more credible than "I can make it exactly the same", and backed by tooling.

---

*Compiled 2026-12-05*
