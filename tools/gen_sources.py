# Writes Data/Sources.lua from OneForAll's data (GPL-3) and QuestieDB (GPL-3, read offline with tools/qdb.py).
#   py -I tools/gen_sources.py
import re, os, sys
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # the BiSFinder folder
A = os.path.dirname(D)                                                # AddOns
OFA = A + "/OneForAll/Data"
CLOSED = {"Molten Core","Blackwing Lair","Zul'Gurub","Ruins of Ahn'Qiraj","Temple of Ahn'Qiraj","Ahn'Qiraj","Naxxramas"}
CLOSED_VENDORS = {14921}
src = {}   # id -> list of (cat, side, text)

# ---- QuestieDB, read offline (tools/qdb.py) --------------------------------------------------------------------
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qdb import row, field, scalar, meta
def qs(v): return v.decode("utf-8", "replace") if isinstance(v, bytes) else v
CLOSED_RAID_ZONES = {2717, 2677, 1977, 3428, 3429, 3456}      # Classic raids: not in the game
DATED_RAID_ZONES = {2159, 3606}                                # Forever raids: open on their date
WORLD_BOSSES = {6109, 12397, 14887, 14888, 14889, 14890}
CLOSED_FACTIONS = {749, 270, 910}
def groups(v):
    """objectives / startedBy are stored as a list or as {position: list}"""
    if isinstance(v, dict): return {k: v[k] for k in v if isinstance(k, int)}
    if isinstance(v, list): return {i + 1: x for i, x in enumerate(v)}
    return {}
def first(e): return e[0] if isinstance(e, list) else e
_npc = {}
def npc_state(n):
    """'closed', 'dated' or None"""
    if n in _npc: return _npc[n]
    st = None
    if n in WORLD_BOSSES: st = "closed"
    else:
        z = scalar(row("Npc", n), 9)
        if z in CLOSED_RAID_ZONES: st = "closed"
        elif z in DATED_RAID_ZONES: st = "dated"
    _npc[n] = st
    return st
_item = {}
def item_state(i, depth=0):
    """'closed' / 'dated' when the item only comes from such content, else None"""
    if i in _item: return _item[i]
    _item[i] = None
    if row("Item", i) is None: return None
    states = []
    for n in field("Item", i, 2) or []: states.append(npc_state(n))
    if depth < 3:
        for c in field("Item", i, 4) or []: states.append(item_state(c, depth + 1))
    if (field("Item", i, 3) or field("Item", i, 14) or field("Item", i, 6)): states.append(None)
    st = None
    if states and all(x is not None for x in states):
        st = "closed" if any(x == "closed" for x in states) else "dated"
    _item[i] = st
    return st
_quest = {}
def quest_state(q, depth=0):
    if q in _quest: return _quest[q]
    _quest[q] = None
    r = row("Quest", q)
    if r is None: return None
    worst = []
    z = scalar(r, 17)
    if isinstance(z, int) and z > 0:
        worst.append("closed" if z in CLOSED_RAID_ZONES else "dated" if z in DATED_RAID_ZONES else None)
    for f in (2, 3):
        g = groups(field("Quest", q, f))
        for n in g.get(1) or []: worst.append(npc_state(first(n)))
        for it in g.get(3) or []: worst.append(item_state(first(it)))
    g = groups(field("Quest", q, 10))
    for c in g.get(1) or []: worst.append(npc_state(first(c)))
    for it in g.get(3) or []: worst.append(item_state(first(it)))
    for rp in g.get(4) or []:
        if first(rp) in CLOSED_FACTIONS: worst.append("closed")
    for it in field("Quest", q, 21) or []: worst.append(item_state(it))
    rep = field("Quest", q, 19)
    if isinstance(rep, list) and rep and rep[0] in CLOSED_FACTIONS: worst.append("closed")
    if depth < 8:
        for p in field("Quest", q, 12) or []: worst.append(quest_state(p, depth + 1))
        singles = field("Quest", q, 13) or []
        if singles:
            ss = [quest_state(p, depth + 1) for p in singles]
            if all(x is not None for x in ss): worst.append("closed" if "closed" in ss else "dated")
    st = "closed" if "closed" in worst else "dated" if "dated" in worst else None
    _quest[q] = st
    return st

def add(i, cat, side, text):
    lst = src.setdefault(int(i), [])
    if (cat, text) not in [(c, t) for c, s, t in lst]: lst.append((cat, side or "", text))

# 1 quest rewards
qr = open(OFA + "/QuestRewards.lua", encoding="utf-8").read()
quests = {int(m.group(1)): m.group(2) for m in re.finditer(r'\[(\d+)\] = "([^"]*)"', qr)}
items_block = re.search(r'items = \[\[(.*?)\]\]', qr, re.S).group(1)
nq = nqclosed = 0
for line in items_block.strip().splitlines():
    p = line.split(",", 3)
    if len(p) < 4: continue
    iid, qids = p[0], [int(x) for x in re.findall(r"\d+", p[2])]
    sides, names = set(), []
    for q in qids:
        f = quests.get(q, "").split("|")
        if f and f[0]: names.append(f[0])
        sides.add(f[3] if len(f) > 3 else "")
    side = "A" if sides == {"A"} else "H" if sides == {"H"} else ""
    states = [quest_state(q) for q in qids]
    if states and all(x == "closed" for x in states): nqclosed += 1; continue
    cat = "R" if states and all(x is not None for x in states) else "q"
    add(iid, cat, side, "Quest: " + (names[0] if names else "?")); nq += 1

# 2 crafted (recipes not tied to closed raids)
rs = open(OFA + "/ReagentSources.lua", encoding="utf-8").read()
mobs = {}
mb = rs[rs.index("FLT.REAGENT_MOBS"):]
for m in re.finditer(r'\[(\d+)\]=\{(.*?)\},?\n', mb):
    mobs[int(m.group(1))] = set(re.findall(r'"([^"]*)"', m.group(2)))
reag = {}
for m in re.finditer(r'\n  \[(\d+)\]=\{(.*?)\},?(?=\n)', rs[:rs.index("FLT.REAGENT_MOBS")]):
    body = m.group(2)
    if re.search(r'\b(v|c|sk)=', body): reag[int(m.group(1))] = False; continue
    any_, all_ = False, True
    d = re.search(r'\bd=\{([^}]*)\}', body)
    for n in (re.findall(r'\d+', d.group(1)) if d else []):
        any_ = True
        if not (mobs.get(int(n), set()) & CLOSED): all_ = False
    oz = re.search(r'\boz=\{(.*)\}', body)
    if oz:
        for z in re.findall(r'\{([^{}]*)\}', oz.group(1)):
            any_ = True
            if not (set(re.findall(r'"([^"]*)"', z)) & CLOSED): all_ = False
    reag[int(m.group(1))] = any_ and all_
PROF = {"FirstAid": "First Aid"}
nc = nclosed = 0
for fn in sorted(os.listdir(OFA + "/Professions")):
    prof = fn[:-4]
    if prof == "BossDrops": continue
    for line in open(OFA + "/Professions/" + fn, encoding="utf-8"):
        m = re.search(r'[{ ,]i=(\d+)', line)
        if not (m and "s=" in line): continue
        closed = False
        sm = re.search(r'src=\{(.*)\}\},?\s*$', line)
        s = sm.group(1) if sm else ""
        ents = re.findall(r'\{(\d+), "([^"]*)", "([^"]*)"', s)
        if ents and "qs=" not in s and all(int(e[0]) in CLOSED_VENDORS or e[2] in CLOSED for e in ents): closed = True
        rm = re.search(r'\br=\{(.*?)\}\}', line)
        for g in re.findall(r'\{(\d+),\d+,', rm.group(1) + "}" if rm else ""):
            if reag.get(int(g)): closed = True
        if closed: nclosed += 1; continue
        add(m.group(1), "c", "", "Crafted: " + PROF.get(prof, prof)); nc += 1

# 3 reputation + 4 sets
arm = open(OFA + "/Armory.lua", encoding="utf-8").read()
RANK = {"4": "Friendly", "5": "Honored", "6": "Revered", "7": "Exalted"}
rep = arm[arm.index("FLT.ARMORY_REPUTATION"):]
nr = 0
for line in rep.splitlines():
    m = re.match(r'\s*\{id=\d+, n="([^"]*)", st=(\d+)(?:, side="([AH])")?', line)
    if not m or m.group(2) == "0": continue
    for it in re.finditer(r'\{(\d+),"[^"]*",(?:"[^"]*"|nil),\d+,[^,]+,(\d+),"gear"', line):
        add(it.group(1), "r", m.group(3), "Reputation: %s (%s)" % (m.group(1), RANK.get(it.group(2), "?"))); nr += 1
sets = arm[arm.index("FLT.ARMORY_SETS"):arm.index("FLT.ARMORY_REPUTATION")]
ns = 0
for line in sets.splitlines():
    m = re.match(r'\s*\{id=\d+, n="([^"]*)", g="[^"]*", st=(\d+)', line)
    if not m or m.group(2) != "1": continue
    side = (re.search(r'side="([AH])"', line) or [None, ""])[1]
    for it in re.finditer(r'\{(\d+),"[^"]*","[^"]*",\d+,[^,]+,\{"([^"]*)"', line):
        t = it.group(2)
        c = "p" if t.startswith("PvP:") else "c" if t.startswith("Crafted:") else "q" if t.startswith("Quest:") else "s"
        add(it.group(1), c, side, t + " (" + m.group(1) + ")"); ns += 1

# 5 dungeon + raid loot from OneForAll's Forever dungeon data (boss and trash loot from wowtbc.gg / foreverchanges.pro)
#   raids (Onyxia's Lair, Hyjal Summit, Barrow Deeps) get cat R: shown once they open
RAID_FILES = {"OnyxiasLair", "HyjalSummit", "BarrowDeeps"}
nd = nraid = 0
ddir = OFA + "/Dungeons"
regs = []   # (instance, its part of the file, raid?): a file can hold more than one (Stratholme: Living / Undead)
for fn in sorted(os.listdir(ddir)):
    whole = open(ddir + "/" + fn, encoding="utf-8").read()
    ms = list(re.finditer(r'DUNGEON_REGISTRY\["([^"]+)"\]', whole))
    for k, m in enumerate(ms):
        end = ms[k + 1].start() if k + 1 < len(ms) else len(whole)
        regs.append((m.group(1), whole[m.start():end], fn[:-4] in RAID_FILES))
for inst, txt, raid in regs:
    cat = "R" if raid else "d"
    pos = 0
    bstart = txt.find("bosses = {")
    tstart = txt.find("trashLoot = {")
    boss = None
    for line in txt.splitlines(True):
        pos += len(line)
        bm = re.match(r'\s*name = "([^"]+)",', line)
        if bm and bstart != -1 and pos > bstart and (tstart == -1 or pos < tstart): boss = bm.group(1)
        im = re.match(r'\s*\{(\d+), "[^"]*", "[^"]*", \d+', line)
        if im and bstart != -1 and pos > bstart:
            who = "Trash" if (tstart != -1 and pos > tstart) else (boss or "?")
            add(im.group(1), cat, "", ("Raid: " if cat == "R" else "Drop: ") + who + " - " + inst)
            if cat == "R": nraid += 1
            else: nd += 1

# 5b boss drops that only OneForAll's drop chance table has (Data/DungeonDropChance.lua: foreverchanges.pro and Wowhead
#   Forever, e.g. Rockfist from Phalanx)
ddc = open(OFA + "/DungeonDropChance.lua", encoding="utf-8").read()
ddc = ddc[ddc.index("FLT.DUNGEON_DROP_CHANCE"):ddc.index("FLT.DUNGEON_DROP_FOREVER")]
ndc, inst = 0, None
for line in ddc.splitlines():
    im = re.match(r'  \["([^"]+)"\] = \{', line)
    if im: inst = im.group(1); continue
    bm = re.match(r'    \["([^"]+)"\] = \{(.*)\},?\s*$', line)
    if not (bm and inst): continue
    for it in re.findall(r'\[(\d+)\]=', bm.group(2)):
        if int(it) not in src:
            add(it, "d", "", "Drop: " + bm.group(1) + " - " + inst); ndc += 1

# 6 items on the pre-raid BiS lists (OneForAll Data/BisLists.lua) that the lists above have no source for:
#   their source from QuestieDB (read offline with tools/qdb.py), else from WEB_FOUND (looked up by hand, Nov 2026)
DUNGEON_NAMES = {}
for m in re.finditer(r'\[(\d+)\] = \{"([^"]+)"', open(A + "/QuestieDB/support/Forever/Zones/dungeons.lua", encoding="utf-8").read()):
    DUNGEON_NAMES[int(m.group(1))] = m.group(2)
RAID_ZONE_IDS = {2159, 2717, 2677, 1977, 3428, 3429, 3456, 3606}
VENDOR_AS = {
    "Mokvar": ("q", "", "Dungeon Set 2 quest chain"),
    "Pix Xizzix": ("v", "", "Vendor: Pix Xizzix (Tarnished Undermine Real)"),
    "Samuel Hawke": ("r", "A", "Reputation: League of Arathor"),
    "Rutherford Twing": ("r", "H", "Reputation: The Defilers"),
    "Illiyana Moonblaze": ("r", "A", "Reputation: Silverwing Sentinels"),
    "Kelm Hargunth": ("r", "H", "Reputation: Warsong Outriders"),
    "Gaelden Hammersmith": ("r", "A", "Reputation: Stormpike Guard"),
    "Grunnda Wolfheart": ("r", "H", "Reputation: Frostwolf Clan"),
    "Creeg Bothunk": ("r", "H", "Reputation: Darkspear Raiders"),
}
# looked up by hand (item pages of Forever databases, quest pages), 23 Nov 2026; None = no source known yet
HYJAL = " (Mount Hyjal)"
WEB_FOUND = {
    18538: ("d", "", "Drop: Cho'Rush the Observer - Dire Maul: North"),
    18316: ("d", "", "Drop: Pusillin - Dire Maul: East"),
    18807: ("q", "H", "Quest: The Darkreaver Menace"),
    221344: ("q", "", "Quest: A Lesson in Literacy"),
    260171: ("q", "", "Quest: Potential Panacea (Azshara)"),
    260185: ("q", "", "Quest: Blackmaw Counter-Offensive (Azshara)"),
    260196: ("q", "", "Quest: Vek'zol (Blasted Lands)"),
    260201: ("q", "", "Quest: Your Final Reward (Azshara)"),
    260208: ("q", "", "Quest: The Head of the Serpent (Azshara)"),
    260211: ("q", "", "Quest: Deadliest Catch (Azshara)"),
    260212: ("q", "", "Quest: Deadliest Catch (Azshara)"),
    270106: ("q", "", "Quest: Dark Vessels (The Hinterlands)"),
    270112: ("q", "", "Quest: Saving Sharpbeak (The Hinterlands)"),
    272186: ("q", "", "Quest: Rot and Regret (Maraudon)"),
    274383: ("q", "", "Quest: Soldier's Solace" + HYJAL),
    275390: ("q", "", "Quest: Water of Hyjal" + HYJAL),
    275630: ("q", "", "Quest: Drawing Down the Malevolent" + HYJAL),
    275668: ("q", "", "Quest: Summit Sentries" + HYJAL),
    275698: ("q", "", "Quest: Drum Up Trouble" + HYJAL),
    275708: ("q", "", "Quest: Bait the Beast" + HYJAL),
    275736: ("q", "", "Quest: Work Well Done" + HYJAL),
    275737: ("q", "", "Quest: Work Well Done" + HYJAL),
    275741: ("q", "", "Quest: Work Well Done" + HYJAL),
    275837: ("q", "", "Quest: A Revenge Now Bitter" + HYJAL),
    276332: ("q", "", "Quest: Wood Remains" + HYJAL),
    276336: ("q", "", "Quest: Yashiro's Windwalk" + HYJAL),
    281586: ("q", "", "Quest: Head Scratcher" + HYJAL),
    281588: ("q", "", "Quest: Head Scratcher" + HYJAL),
    277202: ("q", "", "Quest: Greater Friend of the Library"),
    281636: ("q", "", "Quest: Greater Friend of the Library"),
    281637: ("q", "", "Quest: Greater Friend of the Library"),
    277236: ("q", "", "Quest: Aeonas the Vindicated"),
    271907: ("r", "A", "Reputation: Theramore Expeditionary Force (Honored)"),
    271928: ("r", "A", "Reputation: Theramore Expeditionary Force (Revered)"),
    271936: ("r", "A", "Reputation: Theramore Expeditionary Force (Revered)"),
}
PVP_A = ("Marshal", "Knight-", "Lieutenant Commander", "Chevalier", "Luminous", "Lunarhide", "Dreamhide", "Mooncloth", "Sergeant's Cloak")
PVP_H = ("Warlord", "General", "Legionnaire", "Centurion", "Champion", "Sergeant's Cape", "Blood Guard", "Stone Guard")
boe0 = open(OFA + "/BoeItems.lua", encoding="utf-8").read()
boe_set = set([int(x) for x in re.findall(r'\d+', re.search(r'FLT.BOE_ITEMS = \{([^}]*)\}', boe0).group(1))][0::2])
bl = open(OFA + "/BisLists.lua", encoding="utf-8").read()
bis_ids = []
for m in re.finditer(r'\b[a-z]+ = \{([-0-9, ]+)\}', bl):
    for x in m.group(1).split(","):
        x = x.strip().lstrip("-")
        if x.isdigit() and int(x) not in src and int(x) not in bis_ids: bis_ids.append(int(x))
nl = {"questie": 0, "web": 0, "pvp": 0, "theramore": 0, "boe": 0, "unknown": 0}
for i in bis_ids:
    r = row("Item", i)
    name = (qs(scalar(r, 1)) or "") if r else ""
    if i in WEB_FOUND:
        c, sd, t = WEB_FOUND[i]; add(i, c, sd, t); nl["web"] += 1; continue
    if name.startswith("Premier"):
        sd = "A" if any(k in name for k in PVP_A) else "H" if any(k in name for k in PVP_H) else ""
        add(i, "p", sd, "PvP: honor vendor"); nl["pvp"] += 1; continue
    if name.startswith("Theramore"):
        add(i, "r", "A", "Reputation: Theramore Expeditionary Force (Exalted)"); nl["theramore"] += 1; continue
    done = False
    if r:
        quests = field("Item", i, 6) or []; vend = field("Item", i, 14) or []; drops = field("Item", i, 2) or []
        objs = (field("Item", i, 3) or []) + (field("Item", i, 4) or [])
        if quests:
            add(i, "q", "", "Quest: " + qs(scalar(row("Quest", quests[0]), 1) or "?")); done = True
        elif vend:
            vn = qs(scalar(row("Npc", vend[0]), 1) or "?")
            c, sd, t = VENDOR_AS.get(vn, ("v", "", "Vendor: " + vn)); add(i, c, sd, t); done = True
        elif drops:
            n0 = row("Npc", drops[0]); z = scalar(n0, 9); nn = qs(scalar(n0, 1) or "?")
            if z in RAID_ZONE_IDS: add(i, "R", "", "Raid: " + nn)
            elif z in DUNGEON_NAMES: add(i, "d", "", "Drop: " + nn + " - " + DUNGEON_NAMES[z])
            elif len(drops) > 3: add(i, "l", "", "World drop")
            else: add(i, "l", "", "Drop: " + nn)
            done = True
        elif objs:
            add(i, "l", "", "From a chest"); done = True
        if done: nl["questie"] += 1; continue
    if i in boe_set:
        add(i, "l", "", "World drop (Bind on Equip)"); nl["boe"] += 1; continue
    nl["unknown"] += 1   # no source known: left out (shows only with "Unknown source" ticked, as an unknown item)

# 6b hand-checked sources, whether or not a BiS list has the item
for i, (c, sd, t) in WEB_FOUND.items():
    if i not in src: add(i, c, sd, t)

# 6c Forever Tier 1 (OneForAll Armory, sub "Forever Tier 1"): a token from the raid, turned in to Loren Ravenlock in
#   Mount Hyjal after a dungeon quest. Token drops: method.gg "All WoW Forever tier one raid sets" (17 Dec 2026); gloves
#   and legs: boss not known yet.
TIER1_TOKEN = {
    "Head": "Raid: Onyxia (Tier 1 token) - Onyxia's Lair",
    "Shoulder": "Raid: Kathris the Haunted (Tier 1 token) - Hyjal Summit",
    "Chest": "Raid: The Wild King (Tier 1 token) - Hyjal Summit",
    "Feet": "Raid: Tracker Stillwind (Tier 1 token) - Hyjal Summit",
    "Hands": "Raid: Tier 1 token",
    "Legs": "Raid: Tier 1 token",
}
nt1 = 0
for line in sets.splitlines():
    if 'sub="Forever Tier 1"' not in line: continue
    for it in re.finditer(r'\{(\d+),(?:"[^"]*"|nil),"([A-Za-z]+)"', line):
        t = TIER1_TOKEN.get(it.group(2))
        if t: add(it.group(1), "R", "", t); nt1 += 1

# 6d every other wearable item QuestieDB has a quest or a known vendor for (OneForAll lists no class quests, for one)
ALLIANCE_RACES, HORDE_RACES = 1 | 4 | 8 | 64 | 1024 | 2048, 2 | 16 | 32 | 128 | 256 | 512
def quest_side(q):
    m = scalar(row("Quest", q), 6) or 0
    a, h = m & ALLIANCE_RACES, m & HORDE_RACES
    return "A" if a and not h else "H" if h and not a else ""
nqx = nvx = 0
for m in re.finditer(r"^X-Item-(\d+)-S$", "\n".join(meta().keys()), re.M):
    i = int(m.group(1))
    if i in src or scalar(row("Item", i), 12) not in (2, 4): continue
    name = qs(scalar(row("Item", i), 1)) or ""
    if name.startswith("Premier"):
        sd = "A" if any(k in name for k in PVP_A) else "H" if any(k in name for k in PVP_H) else ""
        add(i, "p", sd, "PvP: honor vendor"); nvx += 1
        continue
    for q in field("Item", i, 6) or []:
        st = quest_state(q)
        if st == "closed": continue
        add(i, "R" if st == "dated" else "q", quest_side(q), "Quest: " + (qs(scalar(row("Quest", q), 1)) or "?")); nqx += 1
        break
    if i in src: continue
    for v in field("Item", i, 14) or []:
        vn = qs(scalar(row("Npc", v), 1) or "")
        if vn in VENDOR_AS:
            c, sd, t = VENDOR_AS[vn]; add(i, c, sd, t); nvx += 1
            break
print("drop chance table", ndc, "tier 1 pieces", nt1, "QuestieDB quest rewards", nqx, "known vendors", nvx)

# 8 vendors / currencies checked by hand on Wowhead Forever (tools/gen_sources.py, EXTRA): items, then "text"
EXTRA = [
    # Tarnished Undermine Real (dungeon bosses 55+, daily) - Pix Xizzix; Wowhead Forever guide, 23 Nov 2026
    ([272437, 272440, 272439, 272438, 272411, 272413, 272414, 272415, 272407, 272406, 272408, 272409,
      272393, 272394, 272395, 272398, 272401, 272396, 272402, 272397, 272399, 272410, 272405, 272403, 272404,
      272428, 272427, 272429, 272430, 272436, 228175, 272435, 272434, 272433, 272431, 228176, 272432],
     "Vendor: Pix Xizzix (Tarnished Undermine Real, from dungeon bosses)"),
]
nv = 0
for ids, text in EXTRA:
    for i in ids:
        add(i, "v", "", text); nv += 1

# 7 BoE list (Classic data: counted as unverified)
boe = open(OFA + "/BoeItems.lua", encoding="utf-8").read()
nums = [int(x) for x in re.findall(r'\d+', re.search(r'FLT.BOE_ITEMS = \{([^}]*)\}', boe).group(1))]
boeids = nums[0::2]

# 9 every other wearable item the game data knows: "old" (a drop / chest / Bind on Equip item whose loot table may have
#   changed) or "unknown" (no source at all). Shown only when their boxes are ticked.
# 8b random suffix green / blue BoE items (OneForAll BoeItems.lua BOE_RANDOM: CMaNGOS, kept to items QuestieDB Forever
#   knows that do not drop only in closed raids): a world drop, and on the auction house
br = re.search(r'FLT.BOE_RANDOM = \{([^}]*)\}', boe)
nbr = 0
for i in [int(x) for x in re.findall(r'\d+', br.group(1))][0::2] if br else []:
    if i not in src: add(i, "l", "", "World drop (Bind on Equip)"); nbr += 1
print("random suffix BoE", nbr)

old = {}; unknown = []
FOREVER_ITEMS, nfd = 250000, 0                         # item IDs from here on were made for WoW Forever
for m in re.finditer(r"^X-Item-(\d+)-S$", "\n".join(meta().keys()), re.M):
    i = int(m.group(1))
    if i in src: continue
    r = row("Item", i)
    if scalar(r, 12) not in (2, 4): continue
    st = item_state(i)
    if st: continue                                    # only from content that is not in the game (yet)
    drops = field("Item", i, 2) or []; objs = (field("Item", i, 3) or []) + (field("Item", i, 4) or [])
    if drops and i >= FOREVER_ITEMS:                   # a Forever item: QuestieDB's drop data is Forever data
        n0 = row("Npc", drops[0]); z = scalar(n0, 9); nn = qs(scalar(n0, 1) or "?")
        if z in DUNGEON_NAMES: add(i, "d", "", "Drop: " + nn + " - " + DUNGEON_NAMES[z])
        else: add(i, "l", "", "World drop" if len(drops) > 3 else "Drop: " + nn)
        nfd += 1
    elif drops:
        n0 = row("Npc", drops[0])
        old[i] = "Old world drop" if len(drops) > 3 else "Old drop: " + qs(scalar(n0, 1) or "?")
    elif objs: old[i] = "Old: from a chest"
    elif i in boe_set: old[i] = "Old world drop (Bind on Equip)"
    elif not field("Item", i, 6) and not field("Item", i, 14): unknown.append(i)

out = ["-- BiSFinder item sources. Generated by tools/gen_sources.py - do not edit by hand. Credits: see CREDITS.md.",
       "-- BF.SRC[itemID] = { \"cat|side|text\", ... }  cat: q quest, c crafted, r reputation, s set, d dungeon, R raid (shown once",
       "-- the raids open), l world drop / chest, v vendor / currency, p PvP; side A / H / empty = both.",
       "-- BF.OLD[itemID] = old drop text (loot tables may have changed); BF.UNKNOWN[itemID] = no known source.",
       "local _, BF = ...", "BF.SRC = {"]
def esc(t): return t.replace("\\", "\\\\").replace('"', '\\"')
for i in sorted(src):
    out.append("  [%d]={%s}," % (i, ",".join('"%s|%s|%s"' % (c, s, esc(t)) for c, s, t in src[i])))
out.append("}")
out.append("BF.OLD = {")
for i in sorted(old): out.append('  [%d]="%s",' % (i, esc(old[i])))
out.append("}")
out.append("BF.UNKNOWN = {" + ",".join("[%d]=true" % i for i in sorted(unknown)) + "}")
open(D + "/Data/Sources.lua", "w", encoding="utf-8", newline="\r\n").write("\n".join(out) + "\n")
print("forever drops", nfd, "quest rewards left out (closed content)", nqclosed, "old", len(old), "unknown", len(unknown), "bis-list items", nl, "vendor/currency", nv, "dungeon(OneForAll)", nd, "raid(later)", nraid, "bis-list only", nl, "quest", nq, "crafted", nc, "crafted left out (closed raids)", nclosed, "reputation", nr, "sets", ns, "dungeon", nd, "boe", len(boeids), "items", len(src))
