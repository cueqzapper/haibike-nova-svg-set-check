# svg-set-check

Checks a folder of SVG icons before you deliver them or put them on a page.

## Use

Python 3.9 or newer, no packages to install, no network.

```
python3 svg_set_check.py icons/
python3 svg_set_check.py icons/ --size 24
```

**Errors** (exit code 1)

- active content: `<script>`, `<foreignObject>`, event handlers, animations that change a link
- a reference that leaves the file: remote images, fonts, CSS, `@import`, other SVG files. A normal web link counts too.
- broken XML, a DOCTYPE with its own entities, no usable `viewBox`
- the same id twice, or a reference to an id that does not exist

**Warnings**

- `<text>`, embedded bitmaps, a `viewBox` that differs from `--size`
- over the whole set: different viewBoxes, different stroke widths, the same id in several files (they clash when inlined on one page)

It also lists every fixed color, so you see which icons do not follow `currentColor`.

## Limits

- This is a check, not a sanitizer. Clean SVGs from strangers with a sanitizer, or show them only through `<img>`.
- Stroke widths are compared as written. Scaling through `transform` is not calculated.
- It does not judge how an icon looks.

Run over 169,353 SVG files of a Linux icon folder: no crash. 129,288 of them have no usable `viewBox`, which is common for desktop icons with a fixed size.

## Test

`python3 test_svg_set_check.py`

MIT licence.
