import json

tree = json.load(open(r"F:\Arcaea crack\_login_tree.json", encoding="utf-8"))


def walk(n, depth=0, out=None):
    out = [] if out is None else out
    if isinstance(n, dict):
        if n.get("__t") == "NodeTree":
            cls = n.get("__cls")
            opts = n.get("options", {}).get("data", {})
            wo = opts.get("widgetOptions", opts)
            nm = wo.get("name", {}).get("__s")
            pos = wo.get("position", {}).get("v")
            size = wo.get("size", {}).get("v")
            ph = opts.get("placeHolder", {}).get("__s")
            txt = opts.get("text", {}).get("__s")
            out.append((depth, nm, cls, pos, size, ph, txt))
        for v in n.values():
            walk(v, depth + 1, out)
    elif isinstance(n, list):
        for v in n:
            walk(v, depth, out)
    return out


rows = walk(tree)
for d, nm, cls, pos, size, ph, txt in rows:
    if nm:
        print(f"{'  '*d}{nm:22s} cls={str(cls):10s} pos={pos} size={size} ph={ph} text={txt}")
