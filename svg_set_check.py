#!/usr/bin/env python3
"""svg-set-check: check a folder of SVG icons before you deliver or embed them.

Usage: svg_set_check.py FOLDER_OR_FILE... [--size 24]
Prints JSON. Errors: active or remote content, broken XML, no usable viewBox.
Warnings: things that make a set inconsistent. Exit code 0 = no error, 1 = error found, 2 = nothing to read.
Standard library only, no network, files are never changed. This is a check, not a sanitizer.
"""
import json, os, re, sys
from xml.parsers import expat

SVG = "http://www.w3.org/2000/svg"
ACTIVE = {"script", "foreignobject", "iframe", "object", "embed", "handler", "listener"}
ANIM = {"animate", "set", "animatetransform", "animatemotion"}
COLORS = {"fill", "stroke", "stop-color", "color", "flood-color", "lighting-color"}
NEUTRAL = {"", "none", "currentcolor", "inherit", "transparent", "context-fill", "context-stroke"}
URL = re.compile(r"url\(\s*['\"]?\s*([^'\")\s]+)", re.I)
LIMIT = 5_000_000

def num(s):
    m = re.fullmatch(r"\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)\s*(?:px)?\s*", s or "", re.I)
    return float(m[1]) if m else None

def css_unescape(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"\\([0-9a-fA-F]{1,6})\s?", lambda m: chr(int(m[1], 16)) if 0 < int(m[1], 16) < 0x110000 else "", s)
    return re.sub(r"\\(.)", r"\1", s)

def check(data, size=None):
    err, warn, ids, refs, colors, strokes, root, depth_style = [], [], [], set(), set(), set(), {}, [0]
    css, count = [], [0]
    def link(value, where):
        v = re.sub(r"[\x00-\x20]", "", value)
        if v.startswith("#"): refs.add(v[1:])
        elif re.match(r"data:image/(png|jpe?g|gif|webp);", v, re.I): warn.append(f"embedded bitmap in {where}")
        elif v: err.append(f"reference that leaves the file in {where}: {v[:80]}")
    def style(text, where):
        text = css_unescape(text)
        if re.search(r"@import", text, re.I): err.append(f"@import in {where}")
        for m in URL.finditer(text): link(m[1], where)
        for k, v in re.findall(r"([\w-]+)\s*:\s*([^;{}]+)", text):
            k = k.lower()
            if k in COLORS: color(v)
            if k == "stroke-width": strokes.add(v.strip())
    def color(v):
        v = v.replace("!important", "").strip().lower()
        if v not in NEUTRAL and not v.startswith("url("): colors.add(v)
    def start(name, attrs):
        ns, _, tag = name.rpartition(" "); low = tag.lower(); count[0] += 1
        a = {k.rpartition(" ")[2].lower(): v for k, v in attrs.items()}
        if not root:
            root.update(a, _tag=low, _ns=ns, _seen=True)
        if low in ACTIVE: err.append(f"active content: <{tag}>")
        if low in ANIM and a.get("attributename", "").lower().split(":")[-1] in ("href", "style") or low in ANIM and a.get("attributename", "").lower().startswith("on"):
            err.append(f"<{tag}> changes {a['attributename']}")
        if low == "style": depth_style[0] += 1
        if low == "text": warn.append("<text>: looks different without the font")
        for k, v in a.items():
            if re.match(r"on[a-z]", k): err.append(f"event handler: {k} on <{tag}>")
            elif k in ("href", "src"): link(v, f"{k} of <{tag}>")
            elif k == "style": style(v, f"style of <{tag}>")
            elif k == "id": ids.append(v)
            elif k == "stroke-width": strokes.add(v.strip())
            elif k in COLORS: color(v)
            if k not in ("href", "src", "style"):
                for m in URL.finditer(css_unescape(v)): link(m[1], f"{k} of <{tag}>")
    def end(name):
        if name.rpartition(" ")[2].lower() == "style" and depth_style[0]:
            depth_style[0] -= 1; style("".join(css), "<style>"); css.clear()
    class Stop(Exception): pass
    def doctype(n, sysid, pubid, internal):
        if internal: raise Stop("DOCTYPE with own entities")       # stops before any entity is expanded
        warn.append("DOCTYPE, not needed")
    def pi(target, text):
        if target.lower() == "xml-stylesheet": err.append("xml-stylesheet instruction")
    p = expat.ParserCreate(namespace_separator=" ")
    p.StartElementHandler, p.EndElementHandler, p.StartDoctypeDeclHandler, p.ProcessingInstructionHandler = start, end, doctype, pi
    p.CharacterDataHandler = lambda t: css.append(t) if depth_style[0] else None
    try: p.Parse(data, True)
    except Stop as e: err.append(str(e))
    except (expat.ExpatError, LookupError, ValueError) as e: err.append(f"broken XML: {e}")
    if root and (root["_tag"] != "svg" or root["_ns"] != SVG): err.append("root is not <svg> in the SVG namespace")
    vb = None
    if root:
        n = [num(x) for x in re.split(r"[\s,]+", root.get("viewbox", "").strip())]
        if len(n) == 4 and None not in n and n[2] > 0 and n[3] > 0:
            vb = n
            if size and (n[2] != size or n[3] != size): warn.append(f"viewBox is {n[2]:g} x {n[3]:g}, expected {size:g} x {size:g}")
        else: err.append("no usable viewBox: the icon will not scale")
    dup = sorted({i for i in ids if ids.count(i) > 1}); lost = sorted(refs - set(ids))
    if dup: err.append("same id used twice: " + ", ".join(dup))
    if lost: err.append("reference to an id that does not exist: " + ", ".join(lost))
    return {"errors": sorted(set(err)), "warnings": sorted(set(warn)), "viewBox": vb, "ids": sorted(set(ids)),
            "colors": sorted(colors), "stroke_widths": sorted(strokes), "elements": count[0], "bytes": len(data)}

def main(a):
    size = None
    if "--size" in a:
        i = a.index("--size"); size = num(a[i + 1]) if i + 1 < len(a) else None
        if not size or size <= 0: print("--size needs a number"); return 2
        a = a[:i] + a[i + 2:]
    files = []
    for p in a:
        if os.path.isdir(p): files += [os.path.join(d, f) for d, _, fs in os.walk(p) for f in fs if f.lower().endswith(".svg")]
        elif os.path.isfile(p): files.append(p)
    if not files: print(__doc__); return 2
    out, owner = {}, {}
    for f in sorted(files):
        if os.path.getsize(f) > LIMIT: out[f] = {"errors": ["file over 5 MB, not read"], "warnings": []}; continue
        with open(f, "rb") as h: out[f] = check(h.read(), size)
        for i in out[f]["ids"]: owner.setdefault(i, []).append(f)
    ok = [r for r in out.values() if "viewBox" in r]
    boxes = sorted({" ".join(f"{x:g}" for x in r["viewBox"]) for r in ok if r["viewBox"]})
    widths = sorted({w for r in ok for w in r["stroke_widths"]})
    clash = {i: fs for i, fs in sorted(owner.items()) if len(fs) > 1}
    res = {"files": len(out), "files_with_errors": sum(bool(r["errors"]) for r in out.values()),
           "set": {"viewBoxes": boxes, "stroke_widths": widths, "fixed_colors": sorted({c for r in ok for c in r["colors"]}), "ids_in_several_files": clash,
                   "warnings": [w for w, t in (("different viewBoxes", len(boxes) > 1), ("different stroke widths", len(widths) > 1), ("same id in several files: they clash when inlined on one page", bool(clash))) if t]},
           "report": out}
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return 1 if res["files_with_errors"] else 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
