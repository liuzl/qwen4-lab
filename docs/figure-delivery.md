# Publishing technical diagrams

Use a static, self-contained SVG for a chart in the article. Keep the high-resolution PNG at its existing URL for click-through, Open Graph and social posts. Give each figure a meaningful alternative text that states the key observation. Use the chart's own aspect ratio and a viewBox. A narrow layout can use a second composition via picture and source. Avoid separate resolution variants for the same vector drawing.

For body charts below the fold, use explicit width and height, responsive CSS, loading="lazy" and decoding="async". Measure critical above-the-fold images separately. Test CJK fallback fonts and inspect label positions at both desktop and mobile widths. PNG downloads preserve the original type rendering even if a browser substitutes fonts.

## Release checks

1. Regenerate charts in a clean checkout. Run the relevant command below. Publishing SVGs does not require replacing the existing PNGs.
2. Run `python3 -SOB scripts/check-figures.py`. Keep each article's inline charts below 50 KiB total before compression. The check covers benchmark diagrams referenced by the Markdown under docs and checks the SVG elements and local links.
3. Verify the published response type and Content-Encoding on each host. Open a cold session, scroll to the end, decode every image and sum PerformanceResourceTiming.encodedBodySize for the article illustrations. Record the viewport and measure again on desktop. Count downloads and social previews separately. Browser prefetch distance varies, so a lazy image may still load immediately.
4. Check every mobile source, PNG download and social image. Inspect the page for horizontal overflow.

## Regenerate

Use Python 3.11 or newer, rsvg-convert and CJK fonts. These scripts write into benchmarks. Font versions can affect the PNG bytes.

```sh
python3 -B scripts/plot_sparkles.py
python3 -B scripts/upgrade/plot.py
python3 -B scripts/plot-regressions.py
python3 -B scripts/plot-upgrades.py
python3 -B scripts/plot-laptop.py
python3 -SOB scripts/check-figures.py
```

The historical laptop chart is redrawn from the published ab2-llama and ab2-on1 rows. The linked original PNG has different typography and the same measurements.
