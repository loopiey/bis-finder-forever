# Writes Data/Details.lua: extra lines for the plan - where a recipe is and what it needs, and where a quest starts.
# Reads OneForAll's data (GPL-3): Data/Professions/*.lua and Data/QuestRewards.lua. Only items that Data/Sources.lua
# lists as crafted or quest rewards are written.
#   python -I tools/gen_details.py [path to AddOns]
import os, re, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # the BiSFinder folder
ADDONS = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(HERE)
OFA = os.path.join(ADDONS, "OneForAll", "Data")

src = open(os.path.join(HERE, "Data", "Sources.lua"), encoding="utf-8").read()
crafted, quested = set(), set()
for m in re.finditer(r'^\s*\[(\d+)\]=\{(.*)\},\s*$', src, re.M):
    if '"c|' in m.group(2): crafted.add(int(m.group(1)))
    if '"q|' in m.group(2): quested.add(int(m.group(1)))

def lua(s): return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

def entries(body):
    """{...}, {...} at the top level of body -> list of inner strings"""
    out, depth, start = [], 0, None
    for i, ch in enumerate(body):
        if ch == "{":
            if depth == 0: start = i + 1
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0: out.append(body[start:i])
    return out

def block(line, key):
    """the {...} after key= (balanced)"""
    m = re.search(r'[{ ,]' + key + r'=\{', line)
    if not m: return None
    i = m.end(); depth = 1; j = i
    while j < len(line) and depth:
        if line[j] == "{": depth += 1
        elif line[j] == "}": depth -= 1
        j += 1
    return line[i:j - 1]

def where(zone, x, y):
    if zone and x: return "%s (%s, %s)" % (zone, x, y)
    return zone or ""

# ---- crafted items --------------------------------------------------------------------------------------------
PROF = {"FirstAid": "First Aid"}
craft = {}
for fn in sorted(os.listdir(os.path.join(OFA, "Professions"))):
    prof = fn[:-4]
    if prof in ("BossDrops", "Cooking", "FirstAid"): continue    # no gear
    for line in open(os.path.join(OFA, "Professions", fn), encoding="utf-8"):
        m = re.search(r'[{ ,]i=(\d+)', line)
        if not (m and "s=" in line): continue
        iid = int(m.group(1))
        if iid not in crafted or iid in craft: continue
        req = re.search(r'\breq=(\d+)', line)
        reag = []
        for e in entries(block(line, "r") or ""):
            p = re.match(r'\s*(\d+),\s*(\d+),\s*"([^"]*)"', e)
            if p: reag.append("%s %s" % (p.group(2), p.group(3)))
        rn = re.search(r'\brn="([^"]*)"', line)
        lines = []          # "side|text"
        s = block(line, "src") or ""
        v = block("{" + s, "v")
        if v:
            for e in entries(v):
                p = re.match(r'\s*\d+,\s*"([^"]*)",\s*"([^"]*)"(?:,\s*\d+,\s*([\d.]+),\s*([\d.]+))?', e)
                if not p: continue
                fac = re.search(r'fac="([AH])"', e)
                lines.append(((fac.group(1) if fac else ""), "Vendor: %s - %s" % (p.group(1), where(p.group(2), p.group(3), p.group(4)))))
        d = block("{" + s, "d")
        if d:
            ds = entries(d)
            for e in ds[:3]:
                p = re.match(r'\s*\d+,\s*"([^"]*)"(?:,\s*"([^"]*)"(?:,\s*\d+,\s*([\d.]+),\s*([\d.]+))?)?', e)
                if p: lines.append(("", "Drop: %s" % p.group(1) + ((" - " + where(p.group(2), p.group(3), p.group(4))) if p.group(2) else "")))
            dn = re.search(r'\bdn=(\d+)', line)
            more = (int(dn.group(1)) if dn else len(ds)) - min(3, len(ds))
            if more > 0: lines.append(("", "Drop: and %d more" % more))
        qs = block("{" + s, "qs")
        if qs:
            for e in entries(qs)[:2]:
                p = re.match(r'\s*\d+,\s*"([^"]*)"', e)
                if p: lines.append(("", "Quest: " + p.group(1)))
        if not rn and not lines:
            lines.append(("", "Known from the start" if "start=true" in line else "Trainer"))
        # vendors: at most 2 per side
        kept, per = [], {}
        for sd, t in lines:
            if (sd, t) in kept: continue
            if t.startswith("Vendor:"):
                per[sd] = per.get(sd, 0) + 1
                if per[sd] > 2: continue
            kept.append((sd, t))
        craft[iid] = (PROF.get(prof, prof), int(req.group(1)) if req else 0, ", ".join(reag), rn.group(1) if rn else "", kept)

# ---- quest rewards --------------------------------------------------------------------------------------------
qr = open(os.path.join(OFA, "QuestRewards.lua"), encoding="utf-8").read()
quests = {int(m.group(1)): m.group(2).split("|") for m in re.finditer(r'\[(\d+)\] = "([^"]*)"', qr)}
items_block = re.search(r'items = \[\[(.*?)\]\]', qr, re.S).group(1)
qinfo = {}
for line in items_block.strip().splitlines():
    p = line.split(",", 3)
    if len(p) < 4 or not p[0].strip().isdigit(): continue
    iid = int(p[0])
    if iid not in quested: continue
    out = qinfo.setdefault(iid, [])
    for q in [int(x) for x in re.findall(r"\d+", p[2])]:
        f = quests.get(q)
        if not f or not f[0]: continue
        f = f + [""] * (16 - len(f))
        name, level, side, giver, mp, x, y = f[0], f[1], f[3], f[7], f[8], f[9], f[10]
        pre = [quests[int(a)][0] for a in re.findall(r"\d+", f[5] + "/" + f[6]) if int(a) in quests][:2]
        # a quest of both sides with a giver per faction: the first giver is for side f[11]
        if f[11] in ("A", "H") and f[12]:
            other = "H" if f[11] == "A" else "A"
            out.append((f[11], name, level, giver, mp, x, y, pre))
            out.append((other, name, level, f[12], f[13], f[14], f[15], pre))
        else:
            out.append((side, name, level, giver, mp, x, y, pre))
    if not out: del qinfo[iid]

# ---- Forever Tier 1: the token goes to Loren Ravenlock (Mount Hyjal, OneForAll QuestPins), who gives a dungeon quest
#      per slot (method.gg "All WoW Forever tier one raid sets", 17 Dec 2026)
TIER1_QUEST = {"Head": "The Eyes of the Spire", "Shoulder": "The Weight of the World",
               "Chest": "Heart of Flesh, Heart of Stone", "Hands": "Blood Pact", "Legs": "A Kingly Tribute",
               "Feet": "The Path of Frost"}
arm = open(os.path.join(OFA, "Armory.lua"), encoding="utf-8").read()
for line in arm.splitlines():
    if 'sub="Forever Tier 1"' not in line: continue
    for it in re.finditer(r'\{(\d+),(?:"[^"]*"|nil),"([A-Za-z]+)"', line):
        if it.group(2) in TIER1_QUEST:
            qinfo[int(it.group(1))] = [("", TIER1_QUEST[it.group(2)], "60", "Loren Ravenlock", "2482", "68.5", "47.8", [])]

def num(s):
    try: return str(int(s))
    except ValueError:
        try: return "%.1f" % float(s)
        except ValueError: return "nil"

o = ["-- BiSFinder plan details. Generated by tools/gen_details.py from OneForAll's data (GPL-3) - do not edit by hand.",
     "-- BF.CRAFT[itemID] = { profession, skill needed, reagents, recipe name, { \"side|where the recipe is\", ... } }",
     "-- BF.QUEST[itemID] = { { side, quest, level, giver, mapID, x, y, { quests needed first } }, ... }",
     "local _, BF = ...", "BF.CRAFT = {"]
for i in sorted(craft):
    pr, rq, rg, rn, ls = craft[i]
    o.append("  [%d]={%s,%d,%s,%s,{%s}}," % (i, lua(pr), rq, lua(rg), lua(rn), ",".join(lua(sd + "|" + t) for sd, t in ls)))
o.append("}")
o.append("BF.QUEST = {")
for i in sorted(qinfo):
    parts = []
    seen = set()
    for sd, name, lv, giver, mp, x, y, pre in qinfo[i]:
        if (sd, name, giver) in seen: continue
        seen.add((sd, name, giver))
        parts.append("{%s,%s,%s,%s,%s,%s,%s,{%s}}" % (lua(sd), lua(name), num(lv), lua(giver), num(mp), num(x), num(y),
                                                     ",".join(lua(p) for p in pre)))
    o.append("  [%d]={%s}," % (i, ",".join(parts)))
o.append("}")
open(os.path.join(HERE, "Data", "Details.lua"), "w", encoding="utf-8", newline="\n").write("\n".join(o) + "\n")
print("crafted", len(craft), "quest items", len(qinfo), "of", len(quested))
