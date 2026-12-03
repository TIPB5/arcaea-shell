"""Extract CSB schema: for each table, ordered slot -> field name (from Get*/Add*
accessor literals in CSParseBinary_generated.h). Emit csb_schema.json."""
import json
import re

H = r"F:\Arcaea crack\research\CSParseBinary_generated.h"
src = open(H, encoding="utf-8", errors="replace").read()

# table structs: "struct Name : private flatbuffers::Table { ... \n};"
# accessor form:  const Type *name() const { return GetPointer<const Type *>(N); }
#                 float x() const { return GetField<float>(N, 0.0f); }
#                 bool a() const { return GetField<uint8_t>(N, 0) != 0; }
NEST = r"(?:[^<>]|<[^<>]*>)*?"
GETTER = re.compile(
    r"\b(?:const )?([\w:<>,\s\*&]+?)[\s\*]+(\w+)\(\)\s*const\s*\{\s*return\s+"
    r"(?:GetPointer<" + NEST + r">\((\d+)\)|GetField<[^>]+>\((\d+)[^)]*\))", re.S)

schema = {}
for m in re.finditer(r"struct (\w+)\s*:\s*private flatbuffers::Table\s*\{(.*?)\n\};", src, re.S):
    name, body = m.group(1), m.group(2)
    fields = {}
    for g in GETTER.finditer(body):
        typ, fname = g.group(1).strip(), g.group(2)
        slot = int(g.group(3) or g.group(4))
        kind = "offset" if g.group(3) else "value"
        fields[slot] = {"name": fname, "type": typ, "kind": kind}
    if fields:
        schema[name] = {str(k): fields[k] for k in sorted(fields)}

out = r"F:\Arcaea crack\research\csb_schema.json"
json.dump(schema, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(f"tables: {len(schema)} -> {out}")
for t in ("NodeTree", "Options", "WidgetOptions", "TextFieldOptions", "ButtonOptions", "TextOptions"):
    if t in schema:
        fs = schema[t]
        print(f"\n{t}: {len(fs)} slots")
        for k in sorted(fs, key=int)[:18]:
            f = fs[k]
            print(f"  [{k:>2}] {f['name']:24s} {f['kind']:6s} {f['type']}")
