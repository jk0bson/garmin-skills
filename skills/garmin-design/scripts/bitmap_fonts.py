#!/usr/bin/env python3
"""Generate Connect IQ bitmap fonts (BMFont .fnt + .png) for every round screen size in a manifest.

Only the characters you list are rendered. Coverage goes in RGB and alpha (antialiased on the watch) and the
line height is trimmed to the glyphs, so TEXT_JUSTIFY_VCENTER centers on the ink.

--font name:path.ttf:em:tracking:characters
  em         size on a 390 px screen, scaled for the other sizes
  tracking   extra letter spacing as a fraction of the em (0 for numbers)
  characters last, so it may contain ':'

Example:
  python3 bitmap_fonts.py --project . \
      --font "big:fonts/MyFont-SemiBold.ttf:96:0:0123456789:.-" \
      --font "label:fonts/MyFont-Medium.ttf:19:0.12:ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 /:-.%+"
Then load them with WatchUi.loadResource(Rez.Fonts.BigFont) and Rez.Fonts.LabelFont.
A name like big_num gives the id BigNumFont.

--strings FILE [--ids REGEX]  (FILE repeatable, e.g. resources-fre/strings/strings.xml)
  Reports every character of the strings that a font containing letters lacks (number-only fonts are skipped).
  --ids limits the check to string ids matching REGEX, e.g. '^L' for labels drawn with a bitmap font; without it
  every string is checked, including settings titles the system font draws. Exit status 1 if any is missing.
  Use it before shipping a translation: "+", "/" and "U with circumflex" were once missing from a released face.

Without --font, --strings only reads: it checks the .fnt files already in --project (the characters they hold)
against the strings, and writes nothing (no .fnt, .png or fonts.xml). Use it with fonts made by your own generator.

Requires Pillow.
"""
import argparse, json, os, re, sys
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont

ATLAS_MAX_H = 1024   # taller atlases waste memory on a watch


def default_devices_dir():
    """where the Connect IQ SDK Manager keeps device files"""
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA", os.path.expanduser("~\\AppData\\Roaming"))
        return os.path.join(appdata, "Garmin", "ConnectIQ", "Devices")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Garmin/ConnectIQ/Devices")
    return os.path.expanduser("~/.Garmin/ConnectIQ/Devices")


DEFAULT_DEVICES = default_devices_dir()


def font_id(name):
    """big_num / big-num -> BigNumFont (a plain name like big stays BigFont)"""
    return "".join(p.capitalize() for p in re.split(r"[-_]", name)) + "Font"


def build(out, name, ttf, size, chars, track):
    font = ImageFont.truetype(ttf, size)
    glyphs = []
    for ch in dict.fromkeys(chars):   # each character once
        l, t, r, b = font.getbbox(ch, anchor="ls")
        glyphs.append((ch, l, t, r, b, round(font.getlength(ch) + track * size)))
    top = min(g[2] for g in glyphs if g[0] != " ")
    base = -top
    bottom = max(g[4] for g in glyphs if g[0] != " ")   # lowest descender (0 for digits)
    pad, atlas_w = 2, 512
    x = y = row_h = 0
    placed = []
    for ch, l, t, r, b, adv in glyphs:
        w, h = r - l, b - t
        if ch == " " or w <= 0 or h <= 0:
            placed.append((ch, 0, 0, 0, 0, l, t, adv)); continue
        if x + w + pad > atlas_w:
            x, y, row_h = 0, y + row_h + pad, 0
        placed.append((ch, x, y, w, h, l, t, adv))
        x += w + pad; row_h = max(row_h, h)
    atlas_h = 1
    while atlas_h < y + row_h + pad:
        atlas_h *= 2
    if atlas_h > ATLAS_MAX_H:
        print(f"warning: {name} at {size} px needs a {atlas_w}x{atlas_h} atlas (over {ATLAS_MAX_H}): list fewer characters")
    img = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))
    for ch, gx, gy, w, h, l, t, adv in placed:
        if w == 0: continue
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).text((-l, -t), ch, font=font, fill=255, anchor="ls")
        img.paste(Image.merge("RGBA", (mask, mask, mask, mask)), (gx, gy))   # coverage in color AND alpha
    img.save(os.path.join(out, name + ".png"))
    lines = [f'info face="{name}" size={size} bold=0 italic=0 charset="" unicode=1 stretchH=100 smooth=1 aa=1 padding=0,0,0,0 spacing=0,0 outline=0',
             f"common lineHeight={base + max(bottom, 0) + 1} base={base} scaleW={atlas_w} scaleH={atlas_h} pages=1 packed=0",
             f'page id=0 file="{name}.png"', f"chars count={len(placed)}"]
    for ch, gx, gy, w, h, l, t, adv in placed:
        lines.append(f"char id={ord(ch)} x={gx} y={gy} width={w} height={h} xoffset={l} yoffset={base + t} xadvance={adv} page=0 chnl=15")
    with open(os.path.join(out, name + ".fnt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def screen_sizes(project, devices):
    """round screen sizes of the devices listed in the manifest"""
    with open(os.path.join(project, "manifest.xml"), encoding="utf-8") as f:
        ids = re.findall(r'iq:product id="([^"]+)"', f.read())
    sizes, skipped = set(), []
    for d in ids:
        path = os.path.join(devices, d, "compiler.json")
        if not os.path.exists(path):
            raise SystemExit(f"device '{d}' is not downloaded: {path} missing (use the SDK Manager)")
        with open(path, encoding="utf-8") as f:
            info = json.load(f)
        # a square resolution is not enough: Venu Sq is 240x240 and Instinct 2 is 176x176, neither is round
        if info.get("deviceFamily", "round-").startswith("round-"):
            sizes.add(info["resolution"]["width"])
        else:
            skipped.append(d)
    if skipped:
        print("not round, using the resources/fonts fallback:", ", ".join(skipped))
    return sorted(sizes)


def check_strings(paths, fonts, id_regex):
    """print the characters of the strings that a font with letters lacks; return how many are missing"""
    text_fonts = [(n, set(chars)) for n, _, _, chars, _ in fonts if sum(c.isalpha() for c in chars) >= 10]
    pattern = re.compile(id_regex) if id_regex else None
    missing = 0
    for path in paths:
        for el in ET.parse(path).getroot().iter("string"):
            if pattern and not pattern.search(el.get("id", "")):
                continue
            text = (el.text or "").strip()
            for n, have in text_fonts:
                lacking = sorted({c for c in text if c not in have and not c.isspace()})
                if lacking:
                    print(f"{path}: string '{el.get('id')}' has no {' '.join(lacking)} in font '{n}'")
                    missing += len(lacking)
    return missing


def project_fonts(project):
    """(name, ttf, em, characters, tracking) of the .fnt files already in the project, one entry per font name"""
    chars = {}
    for root, _, files in os.walk(project):
        for fn in files:
            if fn.endswith(".fnt"):
                with open(os.path.join(root, fn), encoding="utf-8") as f:
                    ids = re.findall(r"^char id=(\d+)", f.read(), re.M)
                chars.setdefault(fn[:-4], set()).update(chr(int(i)) for i in ids)
    return [(n, None, 0, "".join(sorted(c)), 0.0) for n, c in sorted(chars.items())]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=".", help="folder with manifest.xml")
    ap.add_argument("--devices", default=DEFAULT_DEVICES, help="Connect IQ Devices folder")
    ap.add_argument("--font", action="append", default=[], help="name:path.ttf:em:tracking:characters")
    ap.add_argument("--strings", action="append", default=[], help="strings.xml to check against the fonts (repeatable)")
    ap.add_argument("--ids", help="with --strings: only string ids matching this regex")
    args = ap.parse_args()
    if not args.font:   # read-only audit of the .fnt files already in the project
        if not args.strings:
            ap.error("give --font to generate fonts, or --strings to check the existing ones")
        fonts = project_fonts(args.project)
        if not fonts:
            raise SystemExit(f"no .fnt file under {args.project}")
        sys.exit(1 if check_strings(args.strings, fonts, args.ids) else 0)
    fonts = []
    for spec in args.font:
        m = re.fullmatch(r"([^:]+):((?:[A-Za-z]:[\\/])?[^:]+):(\d+):([^:]+):(.+)", spec, re.S)   # the path may start with C:\
        if not m:
            ap.error(f"--font {spec!r}: use name:path.ttf:em:tracking:characters")
        name, ttf, em, track, chars = m.groups()
        fonts.append((name, ttf, int(em), chars, float(track)))

    def build_all(out, screen):
        os.makedirs(out, exist_ok=True)
        for name, ttf, em, chars, track in fonts:
            build(out, name, ttf, max(8, round(em * screen / 390)), chars, track)
        with open(os.path.join(out, "fonts.xml"), "w", encoding="utf-8") as f:
            f.write("<fonts>\n" + "".join(f'    <font id="{font_id(n)}" filename="{n}.fnt" antialias="true" />\n'
                                          for n, *_ in fonts) + "</fonts>\n")

    build_all(os.path.join(args.project, "resources", "fonts"), 260)   # fallback
    sizes = screen_sizes(args.project, args.devices)
    for s in sizes:
        build_all(os.path.join(args.project, f"resources-round-{s}x{s}", "fonts"), s)
    print("fonts for", sizes)
    if args.strings and check_strings(args.strings, fonts, args.ids):
        sys.exit(1)


if __name__ == "__main__":
    main()
