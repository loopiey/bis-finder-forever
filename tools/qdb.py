# Minimal reader for QuestieDB's baked TOC store (base64 CBOR rows). Offline use only.
import base64, struct, re, os
TOC = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "QuestieDB", "QuestieDB_Forever.toc")
_meta = None
def meta():
    global _meta
    if _meta is None:
        _meta = {}
        for line in open(TOC, encoding="utf-8"):
            if line.startswith("## X-"):
                k, _, v = line[3:].rstrip("\r\n").partition(": ")
                _meta[k] = v
    return _meta
def stored(key):
    v = meta().get(key)
    if v is None: return None
    m = re.match(r"^~(\d+)~$", v)
    if m: v = "".join(meta()[key + "-" + str(i)] for i in range(1, int(m.group(1)) + 1))
    return v
def cbor(b, i=0):
    ib = b[i]; mt, ai = ib >> 5, ib & 31; i += 1
    def arg(ai, i):
        if ai < 24: return ai, i
        n = {24: 1, 25: 2, 26: 4, 27: 8}[ai]
        return int.from_bytes(b[i:i+n], "big"), i + n
    if mt == 7:
        if ai == 20: return False, i
        if ai == 21: return True, i
        if ai in (22, 23): return None, i
        if ai == 25:
            h = int.from_bytes(b[i:i+2], "big"); return struct.unpack(">e", b[i:i+2])[0], i + 2
        if ai == 26: return struct.unpack(">f", b[i:i+4])[0], i + 4
        if ai == 27: return struct.unpack(">d", b[i:i+8])[0], i + 8
    n, i = arg(ai, i)
    if mt == 0: return n, i
    if mt == 1: return -1 - n, i
    if mt == 2: return b[i:i+n], i + n
    if mt == 3: return b[i:i+n].decode("utf-8", "replace"), i + n
    if mt == 4:
        out = []
        for _ in range(n): v, i = cbor(b, i); out.append(v)
        return out, i
    if mt == 5:
        out = {}
        for _ in range(n):
            k, i = cbor(b, i); v, i = cbor(b, i); out[k] = v
        return out, i
    if mt == 6: return cbor(b, i)
    raise ValueError("cbor type %d" % mt)
def dec(s):
    return cbor(base64.b64decode(s))[0]
def row(ent, id):
    s = stored("X-%s-%d-S" % (ent, id))
    return dec(s) if s else None
def field(ent, id, idx):
    s = stored("X-%s-%d-%d" % (ent, id, idx))
    return dec(s) if s else None
def scalar(r, idx):
    if r is None: return None
    if isinstance(r, dict): return r.get(idx)
    return r[idx - 1] if len(r) >= idx else None
