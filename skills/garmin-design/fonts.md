# Bitmap fonts

## Why

System fonts change between watches, and many have no vector fonts (`Graphics.getVectorFont` is missing on Forerunner 255S, present on fēnix 7S). A bitmap font makes numbers look the same everywhere and lets you pick the typeface.

## How

1. Pick an OFL typeface and keep its license file next to it.
2. For each round screen size, render only the characters you need (digits and `:.-` for numbers; capitals, accents and a few symbols for labels) at `em × size / 390`.
3. Write a BMFont text `.fnt` and an RGBA `.png` atlas. Put the glyph coverage in R, G, B and A: with coverage only in alpha, the watch draws hard edges.
4. Start the line at the tallest glyph and end it at the lowest descender, so `TEXT_JUSTIFY_VCENTER` centers on the ink. Number fonts without descenders get a line exactly as tall as the digits.
5. Save to `resources-round-WxH/fonts/` with a `fonts.xml`, plus a fallback in `resources/fonts/`.

`scripts/bitmap_fonts.py` does all of this from your manifest's device list. A font named `big_num` gets the id `BigNumFont`; it warns when an atlas is taller than 1024 px; it finds the SDK's `Devices` folder on macOS, Windows and Linux.

Check translations with `--strings`, before shipping:

```sh
python3 bitmap_fonts.py --project . --font "label:..." \
    --strings resources-fre/strings/strings.xml --ids '^L'
```

It lists every character of those strings that a font with letters does not contain, and exits with 1 if any is missing. `--ids` is a regex on string ids (here the labels); without it every string is checked, including settings titles drawn by the system font. Tested on zonely: clean on its real labels, and it caught a planted `Œ` and `~`.

## Pitfalls

- Accented capitals in a font raise its line box: centered text sits low. Give centered capital-only text (pills, badges) its own font without accents.
- Wide humanist typefaces (Amarna) are about 15 % wider than condensed ones (Barlow Condensed) at the same digit height: re-check every slot.
- Proportional digits make a centered number wobble slightly as it changes; acceptable centered, ugly left-aligned.
- Each extra font and size costs memory: a data field on fēnix 8 has 128 KB.
- `Gregorian.info(t, Time.FORMAT_MEDIUM)` returns day and month names in the watch's language (Thai, for one), with glyphs your bitmap font does not have. Use `FORMAT_SHORT` (numbers, 1 = Sunday) and your own names in the strings files (seen by another developer, not verified here). A watch face drew `d.day_of_week` from `FORMAT_MEDIUM` into a Latin-only slab font; fixed with a `Days` string (`SUNMONTUE...`, 3 letters per day, one per language) and `substring`. `bitmap_fonts.py --strings` cannot see system-supplied text: grep `FORMAT_MEDIUM` / `day_of_week` yourself.
- Glyphs go missing in translations: `+`, `/` and `Û` had to be added to fonts after release. Check that every character of every translated string you draw is in the font (seen in Crystal Face, not verified here).
- `bitmap_fonts.py --project P --strings FILE [--ids REGEX]` without `--font` is a read-only audit: it checks the `.fnt` files already in the project (their characters) against the strings and writes nothing, so it is safe with fonts made by your own generator (halo, grain). With `--font` it regenerates every font in `--project`. The `|` of a split list is always reported, ignore it (verified on ephemera).
