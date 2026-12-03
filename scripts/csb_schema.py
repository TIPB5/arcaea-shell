"""Extract CSB schema v2: table slots (incl. GetStruct) + inline struct layouts
from CSParseBinary_generated.h. Emit csb_schema.json:
  { "tables": {T: {vt: {name,type,kind}}}, "structs": {S: [field_types...]} }"""
import json
import re

H = r"F:\Arcaea crack\research\CSParseBinary_generated.h"
src = open(H, encoding="utf-8", errors="replace").read()

NEST = r"(?:[^<>]|<(?:[^<>]|<[^<>]*>)*>)*?"
GETTER = re.compile(
    r"\b(?:const )?([\w:<>,\s\*&]+?)[\s\*]+(\w+)\(\)\s*const\s*\{\s*return\s+"
    r"(?:GetPointer<" + NEST + r">\((\d+)\)"
    r"|GetField<[^>]+>\((\d+)[^)]*\)"
    r"|GetStruct<" + NEST + r">\((\d+)\))", re.S)

tables = {}
for m in re.finditer(r"struct (\w+)\s*:\s*private flatbuffers::Table\s*\{(.*?)\n\};", src, re.S):
    name, body = m.group(1), m.group(2)
    fields = {}
    for g in GETTER.finditer(body):
        typ, fname = g.group(1).strip(), g.group(2)
        slot = int(g.group(3) or g.group(4) or g.group(5))
        kind = "offset" if g.group(3) else ("struct" if g.group(5) else "value")
        typ = re.sub(r"\s+", " ", typ.strip())
        typ = typ.replace("const ", "").replace(" *", "*").strip()
        fields[slot] = {"name": fname, "type": typ, "kind": kind}
    if fields:
        tables[name] = {str(k): fields[k] for k in sorted(fields)}

structs = {}
for m in re.finditer(r"(?:struct\s+)?MANUALLY_ALIGNED_STRUCT\((\d+)\)\s+(\w+)\s*\{(.*?)\n\};", src, re.S):
    align, name, body = m.group(1), m.group(2), m.group(3)
    tys = re.findall(r"^\s*((?:int|uint|float|double|bool)[\w]*)\s+(\w+);", body, re.M)
    if tys:
        structs[name] = [t for t, _ in tys]

out = {"tables": tables, "structs": structs}
json.dump(out, open(r"F:\Arcaea crack\research\csb_schema.json", "w", encoding="utf-8"),
          indent=1, ensure_ascii=False)
print(f"tables: {len(tables)}, structs: {len(structs)}")
for t in ("NodeTree", "WidgetOptions", "TextFieldOptions"):
    fs = tables.get(t, {})
    print(f"\n{t}: {len(fs)} slots")
    for k in sorted(fs, key=int):
        f = fs[k]
        print(f"  VT{k:>3}] {f['name']:22s} {f['kind']:6s} {f['type']}")
print("\nstructs:", {k: v for k, v in list(structs.items())[:8]})
