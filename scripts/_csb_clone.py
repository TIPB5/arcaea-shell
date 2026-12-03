"""Clone username_field -> server_field in Login.csb, rebuild + verify."""
import copy
import json
import sys

sys.path.insert(0, r"F:\Arcaea crack")
import runpy

runpy.run_path(r"F:\Arcaea crack\_csb_schema.py")
import csb_lib

CSB = r"F:\Arcaea crack\apk_extracted\assets\layouts\mainmenu\network\Login.csb"
OUT = r"F:\Arcaea crack\_Login_server.csb"

tree = csb_lib.load(CSB)


def find_field(n, out=None):
    out = [] if out is None else out
    if isinstance(n, dict):
        if n.get("__t") == "NodeTree":
            opts = n.get("options", {}).get("data", {})
            wo = opts.get("widgetOptions", opts)
            nm = wo.get("name", {}).get("__s")
            if nm:
                out.append((n, nm))
        for v in n.values():
            find_field(v, out)
    elif isinstance(n, list):
        for v in n:
            find_field(v, out)
    return out


nodes = find_field(tree)
by_name = {nm: n for n, nm in nodes}
src = by_name["username_field"]
parent = None
for n, nm in nodes:
    kids = n.get("children", {}).get("__v") if isinstance(n.get("children"), dict) else None
    if kids and any(c is src for c in kids):
        parent = n
        break
assert parent is not None, "parent of username_field not found"

clone = copy.deepcopy(src)
opts = clone["options"]["data"]
wo = opts["widgetOptions"]
wo["name"]["__s"] = "server_field"
opts["placeHolder"]["__s"] = "Server Address"
opts["text"]["__s"] = ""
# midpoint between username row (y=435) and password row (y=354)
wo["position"]["v"][1] = 394.5

kids = parent["children"]["__v"]
idx = next(i for i, c in enumerate(kids) if c is src)
kids.insert(idx + 1, clone)

blob = csb_lib.Enc().encode(tree)
open(OUT, "wb").write(blob)
print(f"rebuilt CSB: {len(blob)} bytes -> {OUT}")

# verify: re-decode and confirm server_field exists with expected geometry
tree2 = csb_lib.Dec(blob).root("CSParseBinary")
names2 = {nm: n for n, nm in find_field(tree2)}
assert "server_field" in names2, "server_field missing after rebuild"
n2 = names2["server_field"]
o2 = n2["options"]["data"]
w2 = o2["widgetOptions"]
print("verify server_field:")
print("   name :", w2["name"]["__s"])
print("   ph   :", o2["placeHolder"]["__s"])
print("   pos  :", w2["position"]["v"])
print("   size :", w2["size"]["v"])
print("   class:", n2.get("__cls"))
print("widget count:", len(names2), "(orig", len(nodes), "+1)")
