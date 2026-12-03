import json
import sys

sys.path.insert(0, r"F:\Arcaea crack")
import runpy

runpy.run_path(r"F:\Arcaea crack\_csb_schema.py")   # regenerates csb_schema.json
import importlib
import csb_lib
importlib.reload(csb_lib)

CSB = r"F:\Arcaea crack\apk_extracted\assets\layouts\mainmenu\network\Login.csb"

tree = csb_lib.load(CSB)
open(r"F:\Arcaea crack\_login_tree.json", "w", encoding="utf-8").write(
    json.dumps(tree, ensure_ascii=False, indent=1))
print("root keys:", list(tree.keys()))


def names(n, out=None):
    out = [] if out is None else out
    if isinstance(n, dict):
        nm = n.get("name")
        if isinstance(nm, dict) and "__s" in nm:
            out.append((n.get("__t"), n.get("__cls"), nm["__s"]))
        for v in n.values():
            names(v, out)
    elif isinstance(n, list):
        for v in n:
            names(v, out)
    return out


print("\nnamed widgets:")
for t, c, nm in names(tree):
    print(f"  {nm:22s} cls={c} table={t}")

# round trip
blob = csb_lib.Enc().encode(tree)
print(f"\nencoded {len(blob)} bytes (orig 8820)")
tree2 = csb_lib.Dec(blob).root("CSParseBinary")
j1 = json.dumps(tree, sort_keys=True, ensure_ascii=False)
j2 = json.dumps(tree2, sort_keys=True, ensure_ascii=False)
print("round-trip identical:", j1 == j2)
if j1 != j2:
    import difflib
    d = list(difflib.unified_diff(j1.split(","), j2.split(","), lineterm=""))
    print("\n".join(d[:40]))
open(r"F:\Arcaea crack\_login_rebuilt.csb", "wb").write(blob)
