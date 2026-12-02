import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from svg_set_check import check
def svg(body="", root='viewBox="0 0 24 24"', pre=""):
    return check(f'{pre}<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" {root}>{body}</svg>'.encode(), 24)
good = svg('<defs><linearGradient id="g"/></defs><path d="M0 0h4" fill="url(#g)" stroke="currentColor" stroke-width="2"/>')
assert not good["errors"] and not good["warnings"] and good["colors"] == [] and good["stroke_widths"] == ["2"], good
bad = {"script": "<script>1</script>", "handler": '<path onclick="x()"/>', "foreign": "<foreignObject/>",
  "remote": '<image href="https://a.example/x.png"/>', "xlink": '<use xlink:href="other.svg#a"/>', "js": '<a href="java&#10;script:x()"/>',
  "css url": '<path style="fill:url(//a.example/x)"/>', "css escape": r'<style>a{fill:u\72l(https://a.example/x)}</style>', "import": '<style>@import "x.css";</style>',
  "attr url": '<path fill="url(https://a.example/x#g)"/>', "set": '<a><set attributeName="href" to="javascript:x()"/></a>', "anim on": '<set attributeName="onclick" to="x"/>',
  "svg data": '<image href="data:image/svg+xml;base64,AA"/>', "dup": '<g id="a"/><g id="a"/>', "lost": '<use href="#nope"/>', "prefixed script": '<s:script xmlns:s="http://www.w3.org/2000/svg">1</s:script>'}
for k, b in bad.items(): assert svg(b)["errors"], k
assert svg(root='width="24"')["errors"] and svg(root='viewBox="0 0 0 24"')["errors"]
assert "expected 24" in svg(root='viewBox="0 0 16 16"')["warnings"][0]
assert svg(pre='<!DOCTYPE svg [<!ENTITY a "b">]>')["errors"] == ["DOCTYPE with own entities"]
assert svg(pre='<?xml-stylesheet href="a.css"?>')["errors"]
assert check(b"<svg")["errors"] and check(b"")["errors"] and check(b"<html/>")["errors"]
assert svg('<path fill="#F00" style="stroke: blue"/>')["colors"] == ["#f00", "blue"]
t = tempfile.mkdtemp()
for n, w in (("a", 1), ("b", 2)): open(f"{t}/{n}.svg", "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><g id="x" stroke-width="{w}"/></svg>')
tool = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "svg_set_check.py")]
r = subprocess.run(tool + [t, "--size", "24"], capture_output=True, text=True); j = json.loads(r.stdout)
assert r.returncode == 0 and len(j["set"]["warnings"]) == 2 and "x" in j["set"]["ids_in_several_files"], j
assert subprocess.run(tool, capture_output=True).returncode == 2
print("all tests passed")
