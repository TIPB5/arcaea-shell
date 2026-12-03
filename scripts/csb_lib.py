"""Schema-guided CSB (Cocos Studio 2.1 flatbuffer) decoder + canonical encoder.

Tree node forms:
  {"__s": "..."}                      string
  {"__v": [...]}                      vector (items are tree nodes / scalars)
  {"__t": "<TableName>", ...fields}   table (fields keyed by schema name)
  scalars: int / float / bool-as-int

Union wrapper (Options.data) is discriminated by NodeTree.classname (CSB 2.1).
encode() emits canonical flatbuffers (depth-first, inline vtables) that decodes
back to the identical tree — used to rebuild Login.csb with added widgets.
"""
import json
import re
import struct

S = json.load(open(r"F:\Arcaea crack\research\csb_schema.json", encoding="utf-8"))
TABLES = S["tables"]
STRUCTS = S["structs"]

CLASS_OPTIONS = {
    "Node": "WidgetOptions", "SingleNode": "SingleNodeOptions",
    "Sprite": "SpriteOptions", "Particle": "ParticleSystemOptions",
    "GameMap": "GameMapOptions", "Button": "ButtonOptions",
    "CheckBox": "CheckBoxOptions", "ImageView": "ImageViewOptions",
    "Text": "TextOptions", "TextAtlas": "TextAtlasOptions",
    "TextBMFont": "TextBMFontOptions", "TextField": "TextFieldOptions",
    "LoadingBar": "LoadingBarOptions", "Slider": "SliderOptions",
    "Panel": "PanelOptions", "ScrollView": "ScrollViewOptions",
    "PageView": "PageViewOptions", "ListView": "ListViewOptions",
    "ProjectNode": "ProjectNodeOptions", "ComAudio": "ComAudioOptions",
}

SIZES = {"int8_t": 1, "uint8_t": 1, "int16_t": 2, "uint16_t": 2,
         "int32_t": 4, "uint32_t": 4, "float": 4, "double": 8}
ALIGN = {"int8_t": 1, "uint8_t": 1, "int16_t": 2, "uint16_t": 2,
         "int32_t": 4, "uint32_t": 4, "float": 4, "double": 8}


def _is_table_type(t):
    return t.endswith(">") or t.endswith("Table") or t in TABLES or t == "Options"


class Dec:
    def __init__(self, buf):
        self.b = buf

    def u32(self, p):
        return struct.unpack_from("<I", self.b, p)[0]

    def i32(self, p):
        return struct.unpack_from("<i", self.b, p)[0]

    def u16(self, p):
        return struct.unpack_from("<H", self.b, p)[0]

    def root(self, tname):
        return self._table(self.u32(0), tname)

    def _slots(self, tpos):
        vt = tpos - self.i32(tpos)
        n = (self.u16(vt) - 4) // 2
        return {i: tpos + self.u16(vt + 4 + 2 * i)
                for i in range(n) if self.u16(vt + 4 + 2 * i)}

    def _table(self, tpos, tname, cls=None):
        node = {"__t": tname}
        schema = TABLES.get(tname, {})
        slots = self._slots(tpos)
        if tname == "NodeTree" and 0 in slots:
            cls = self._cstr(slots[0] + self.u32(slots[0]))
            node["__cls"] = cls
        for j, p in sorted(slots.items()):
            vt = 4 + 2 * j
            meta = schema.get(str(vt))
            try:
                if meta is None:
                    node[f"__slot{vt}"] = self._raw_or_off(p)
                    continue
                name, typ, kind = meta["name"], meta["type"], meta["kind"]
                if kind == "value":
                    node[name] = self._scalar(p, typ)
                elif kind == "struct":
                    node[name] = self._struct(p, typ)
                else:
                    node[name] = self._ref(p, typ, cls)
            except Exception as e:
                raise RuntimeError(f"decoding {tname}.VT{vt}({meta and meta.get('name')}) at 0x{p:x}: {e}")
        return node

    def _scalar(self, p, typ):
        if "float" in typ:
            return struct.unpack_from("<f", self.b, p)[0]
        if typ in ("int8_t",):
            return struct.unpack_from("<b", self.b, p)[0]
        if typ in ("uint8_t",):
            return self.b[p]
        return struct.unpack_from("<i", self.b, p)[0]

    def _struct(self, p, typ):
        layout = STRUCTS.get(typ, [])
        out = []
        for ft in layout:
            out.append(self._scalar(p, ft))
            p += SIZES.get(ft, 4)
        return {"__st": typ, "v": out}

    def _cstr(self, p):
        n = self.u32(p)
        return self.b[p + 4:p + 4 + n].decode("utf-8", "replace")

    def _ref(self, p, typ, cls):
        tgt = p + self.u32(p)
        if "String" in typ:
            return {"__s": self._cstr(tgt)}
        if "Vector" in typ:
            inner = re.search(r"Offset<(\w+)>", typ)
            n = self.u32(tgt)
            items = []
            for i in range(n):
                ep = tgt + 4 + 4 * i
                if inner:
                    items.append(self._table(ep + self.u32(ep), inner.group(1)))
                elif "String" in typ:
                    items.append({"__s": self._cstr(ep + self.u32(ep))})
                else:
                    items.append(self._scalar(ep, "int32_t")
                                 if "int" in typ else self._scalar(ep, "float"))
            return {"__v": items}
        if typ == "Options":
            return self._table(tgt, "Options", cls)
        if typ == "Table":  # Options.data union -> concrete by classname
            return self._table(tgt, CLASS_OPTIONS.get(cls or "", "WidgetOptions"))
        return self._table(tgt, typ)

    def _raw_or_off(self, p):
        tgt = p + self.u32(p)
        return {"__slot_raw": hex(tgt)}


class Enc:
    def __init__(self):
        self.buf = bytearray()

    def _align(self, a):
        while len(self.buf) % a:
            self.buf.append(0)

    def encode(self, node):
        self.buf = bytearray(b"\x00\x00\x00\x00")   # root uoffset header
        pos = self._write(node)
        struct.pack_into("<I", self.buf, 0, pos)     # pos already includes header
        return bytes(self.buf)

    def _write(self, node):
        if isinstance(node, (int, float)):
            raise ValueError("scalar at offset position")
        if "__s" in node:
            self._align(4)
            pos = len(self.buf)
            d = node["__s"].encode("utf-8")
            self.buf += struct.pack("<I", len(d)) + d + b"\x00"
            return pos
        if "__v" in node:
            self._align(4)
            pos = len(self.buf)
            self.buf += struct.pack("<I", len(node["__v"]))
            slots = []
            for it in node["__v"]:
                self._align(4)
                slots.append(len(self.buf))
                self.buf += struct.pack("<I", 0)
            for slot, it in zip(slots, node["__v"]):
                t = self._write(it)
                struct.pack_into("<I", self.buf, slot, t - slot)
            return pos
        return self._table(node)

    def _table(self, node):
        tname = node["__t"]
        schema = TABLES.get(tname, {})
        byname = {m["name"]: (int(k), m) for k, m in schema.items()}
        self._align(4)
        tpos = len(self.buf)
        self.buf += struct.pack("<i", 0)  # vtable backref, patched later
        entries = []
        off_fields = []                   # (slot_abs, name) - filled after body
        maxj = -1
        for name, val in node.items():
            if name.startswith("__") or val is None or name not in byname:
                continue
            vt, meta = byname[name]
            j = vt // 2 - 2
            maxj = max(maxj, j)
            kind, typ = meta["kind"], meta["type"]
            if kind == "value":
                self._align(ALIGN.get(typ, 4))
                fp = len(self.buf) - tpos
                if "float" in typ:
                    self.buf += struct.pack("<f", float(val))
                elif typ == "uint8_t":
                    self.buf += struct.pack("<B", int(val))
                else:
                    self.buf += struct.pack("<i", int(val))
                entries.append((j, fp))
            elif kind == "struct":
                layout = STRUCTS.get(typ, [])
                al = max([ALIGN.get(t, 4) for t in layout], default=4)
                self._align(al)
                fp = len(self.buf) - tpos
                for ft, fv in zip(layout, val["v"]):
                    if "float" in ft:
                        self.buf += struct.pack("<f", float(fv))
                    elif ft == "uint8_t":
                        self.buf += struct.pack("<B", int(fv))
                    else:
                        self.buf += struct.pack("<i", int(fv))
                entries.append((j, fp))
            else:
                self._align(4)
                fp = len(self.buf) - tpos
                self.buf += struct.pack("<I", 0)
                entries.append((j, fp))
                off_fields.append((tpos + fp, name, val))
        # children AFTER the body so relative uoffsets stay positive
        for slot_abs, name, val in off_fields:
            child_pos = self._write(val)
            struct.pack_into("<I", self.buf, slot_abs, child_pos - slot_abs)
        # inline vtable (signed backref handles vtable-after-table)
        self._align(2)
        vpos = len(self.buf)
        nfields = maxj + 1
        self.buf += struct.pack("<HH", 4 + 2 * nfields, 4 + 4 * len(entries))
        offmap = {j: fp for j, fp in entries}
        for k in range(nfields):
            self.buf += struct.pack("<H", offmap.get(k, 0))
        struct.pack_into("<i", self.buf, tpos, tpos - vpos)
        return tpos


def load(path):
    return Dec(open(path, "rb").read()).root("CSParseBinary")


def save(tree, path):
    open(path, "wb").write(Enc().encode(tree))
