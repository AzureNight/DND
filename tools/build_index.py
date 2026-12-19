#!/usr/bin/env python3
"""Build a searchable index of the D&D 2024 reference PDFs in reference/.

Outputs:
  reference/index.json  - machine-readable index (monsters, classes, spells)
  reference/INDEX.md    - human-readable tables generated from the same data

Sources:
  Monster Manual 2024: page numbers come from the "Index of Stat Blocks" on
    PDF pages 6-7, read with OCR (rapidocr). Book page + 3 = PDF page.
  Player's Handbook 2024: page numbers come from the PDF's own bookmarks
    (outline). Outline pages are PDF pages; the printed page is PDF page + 1.

Requires: pymupdf, numpy, rapidocr_onnxruntime (OCR runs only if no cache).
"""
import datetime
import json
import os
import re
import difflib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM_PDF = os.path.join(ROOT, "reference", "Monster-Manual-2024.pdf")
PHB_PDF = os.path.join(ROOT, "reference", "Players-Handbook-2024.pdf")
DMG_PDF = os.path.join(ROOT, "reference", "Dungeon-Masters-Guide-2024.pdf")
OUT_JSON = os.path.join(ROOT, "reference", "index.json")
OUT_MD = os.path.join(ROOT, "reference", "INDEX.md")
OCR_DIR = os.path.join(ROOT, "tools", ".ocr_cache")
OCR_CACHE = os.path.join(OCR_DIR, "mm_toc_ocr_300dpi.json")
DMG_OCR_CACHE = os.path.join(OCR_DIR, "dmg_magic_items_300dpi.json")

MM_PAGE_OFFSET = 3  # PDF page = book page + 3
DMG_PAGE_OFFSET = 4  # PDF page = printed page + 4
DMG_ITEM_PAGES = list(range(231, 330))  # PDF pages of "Magic Items A-Z"

# ---------------------------------------------------------------- MM helpers

# Column x-ranges (pixels at 300 dpi) of the two contents pages.
TOC_COLS = {6: [0, 720, 1230, 1745, 3000], 7: [0, 660, 1180, 1700, 3000]}

# Rows on the contents pages that are not monsters (section headings, lists).
DROP = {
    ("How to Use a Monster", 5), ("Stat Block Overview", 5), ("Monster Entries", 5),
    ("Parts ofa Stat Block", 6), ("Running a Monster", 8), ("Monsters A to Z", 10),
    ("App A:Animals", 348), ("of Smothering", 17), ("App B:Monster List", 374),
    ("Monster Conversions", 374), ("Habitat", 75), ("Monst ersby Grous", 381),
    ("Chaleng e Rat ing", 82),
}

# OCR name fixes (raw -> correct name as printed in the book).
RENAME = {
    "Abom in Y t": "Abominable Yeti",
    "Adultlack Dragon": "Adult Black Dragon",
    "Ancient BRra ss Dragon": "Ancient Brass Dragon",
    "Archhag": "Arch-hag",
    "Black Dragon Wyrm ling": "Black Dragon Wyrmling",
    "Blobof Annihilation": "Blob of Annihilation",
    "Brass Dragon Wyr ling": "Brass Dragon Wyrmling",
    "Deat Knight Aspirant": "Death Knight Aspirant",
    "Ghast Gravecaler": "Ghast Gravecaller",
    "Gnoll Fangof Yeenoghu": "Gnoll Fang of Yeenoghu",
    "Gold Dragon Wyrm ling": "Gold Dragon Wyrmling",
    "Invisi e St lk r": "Invisible Stalker",
    "Lizardolk Geomance": "Lizardfolk Geomancer",
    "Mane Vaporpaw": "Manes Vaporspawn",
    "Merolk Wavebender": "Merfolk Wavebender",
    "Minotaurof Baphomet": "Minotaur of Baphomet",
    "Planatar": "Planetar",
    "Pseudodraon": "Pseudodragon",
    "Psychic Gr y Oo": "Psychic Gray Ooze",
    "Saber Tot h e ig er": "Saber-Toothed Tiger",
    "Salamander Ffire Snake": "Salamander Fire Snake",
    "Inferno Master": "Salamander Inferno Master",
    "Sphinxof Valor": "Sphinx of Valor",
    "Sphinxof Wonder": "Sphinx of Wonder",
    "Sprit": "Sprite",
    "Swarmof Bats": "Swarm of Bats",
    "Swarmof Crawling Claws": "Swarm of Crawling Claws",
    "Swarm of Insect": "Swarm of Insects",
    "Swarmof Larva": "Swarm of Larvae",
    "Swarmof Lemures": "Swarm of Lemures",
    "Swarm of Rat": "Swarm of Rats",
    "Swarmof Ravens": "Swarm of Ravens",
    "Venomous Snakes": "Swarm of Venomous Snakes",
    "Tough Bos": "Tough Boss",
    "Vampir Night ringe": "Vampire Nightbringer",
    "Yuan-ti Malison(Type 1)": "Yuan-ti Malison (Type 1)",
    "Yuan-ti Malison(Type3)": "Yuan-ti Malison (Type 3)",
}

# Book page numbers that OCR read wrongly; checked against the contents pages.
PAGE_FIX = {
    "Blob of Annihilation": 47,
    "Centaur Trooper": 67,
    "Death Knight Aspirant": 93,
    "Giant Boar": 355,
    "Gnoll Fang of Yeenoghu": 141,
    "Imp": 177,
    "Manes Vaporspawn": 201,
    "Pixie Wonderbringer": 244,
    "Purple Worm": 250,
    "Wight": 332,
    "Worg": 335,
    "Young Brass Dragon": 54,
    "Young Gold Dragon": 144,
}

# Entries the OCR split over two boxes and could not pair; read from the
# contents pages.
ADD = [
    ("Aarakocra Aeromancer", 10),
    ("Animated Flying Sword", 17),
    ("Animated Rug of Smothering", 17),
    ("Berserker Commander", 57),
    ("Bugbear Warrior", 62),
    ("Bulette", 63),
    ("Death Cultist", 86),
    ("Githyanki Knight", 135),
    ("Githyanki Warrior", 134),
    ("Green Hag", 156),
    ("Lizardfolk Sovereign", 197),
    ("Young Black Dragon", 38),
    ("Yuan-ti Malison (Type 2)", 343),
]


def ocr_mm_contents():
    """OCR the two contents pages (PDF pages 6-7) at 300 dpi."""
    import numpy as np
    import pymupdf
    from rapidocr_onnxruntime import RapidOCR

    if os.path.exists(OCR_CACHE):
        return json.load(open(OCR_CACHE))
    ocr = RapidOCR()
    doc = pymupdf.open(MM_PDF)
    raw = []
    for idx in (5, 6):
        pix = doc[idx].get_pixmap(dpi=300)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        res, _ = ocr(img)
        for box, txt, _conf in res:
            raw.append({"page": idx + 1, "x": float(box[0][0]), "y": float(box[0][1]), "text": txt})
    os.makedirs(os.path.dirname(OCR_CACHE), exist_ok=True)
    json.dump(raw, open(OCR_CACHE, "w"))
    return raw


def parse_mm_contents(raw):
    """Turn OCR boxes into (name, book page) rows, one per entry."""
    rows = []
    for page in (6, 7):
        items = [r for r in raw if r["page"] == page]
        b = TOC_COLS[page]
        for ci in range(4):
            col = sorted([r for r in items if b[ci] <= r["x"] < b[ci + 1]],
                         key=lambda r: (r["y"], r["x"]))
            groups = []
            for r in col:
                if groups and abs(r["y"] - groups[-1]["y"]) <= 12:
                    groups[-1]["parts"].append(r)
                else:
                    groups.append({"y": r["y"], "parts": [r]})
            for g in groups:
                parts = sorted(g["parts"], key=lambda r: r["x"])
                rows.append({"page": page, "col": ci + 1, "y": round(g["y"]),
                             "text": " ".join(p["text"].strip() for p in parts)})
    out = []
    for r in rows:
        t = re.sub(r"\.\.+", " .... ", r["text"])
        t = re.sub(r"\s+", " ", t).strip()
        m = re.search(r"(\d[\d\s.]*)$", t)
        if not m:
            continue
        digits = re.sub(r"\D", "", m.group(1))
        left = t[:m.start()].rstrip(" .").replace(" .... ", " ").strip()
        name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", left)
        name = re.sub(r"[.\s]+", " ", name).strip()
        if not digits or len(digits) > 3 or not (5 <= int(digits) <= 400):
            continue
        if len(re.sub(r"[^A-Za-z]", "", name)) < 3:
            continue
        out.append((name, int(digits)))
    return out


def norm(s):
    return re.sub(r"[^a-z]", "", s.lower())


def name_score(name, page_text):
    """Best fuzzy match of the name inside the page text (OCR tolerant)."""
    n = norm(name)
    t = norm(page_text)
    if len(n) < 3 or len(t) < len(n):
        return 0.0
    best, step = 0.0, max(1, len(n) // 5)
    for j in range(0, len(t) - len(n) + 1, step):
        r = difflib.SequenceMatcher(None, n, t[j:j + len(n)]).ratio()
        if r > best:
            best = r
    return best


def build_monsters():
    import pymupdf

    doc = pymupdf.open(MM_PDF)
    rows = parse_mm_contents(ocr_mm_contents())
    monsters = []
    texts = {}

    def page_text(pdf_page):
        if pdf_page not in texts:
            texts[pdf_page] = doc[pdf_page - 1].get_text()
        return texts[pdf_page]

    for name, book_page in rows:
        if (name, book_page) in DROP:
            continue
        name = RENAME.get(name, name)
        book_page = PAGE_FIX.get(name, book_page)
        monsters.append({"name": name, "book_page": book_page,
                         "pdf_page": book_page + MM_PAGE_OFFSET})
    for name, book_page in ADD:
        monsters.append({"name": name, "book_page": book_page,
                         "pdf_page": book_page + MM_PAGE_OFFSET})

    # Drop duplicates, then check each entry against the page text.
    seen, unique = set(), []
    for m in monsters:
        if m["name"] in seen:
            continue
        seen.add(m["name"])
        unique.append(m)
    monsters = unique
    low = []
    for m in monsters:
        m["match"] = round(name_score(m["name"], page_text(m["pdf_page"])), 2)
        if m["match"] < 0.6:
            low.append(m)
    monsters.sort(key=lambda m: m["name"].lower())
    return monsters, low


# ----------------------------------------------------------------- PHB part

def build_phb():
    import pymupdf

    doc = pymupdf.open(PHB_PDF)
    toc = doc.get_toc()

    def chapter(title_part):
        s = next(i for i, t in enumerate(toc) if t[0] == 1 and title_part in t[1])
        e = next(i for i, t in enumerate(toc) if i > s and t[0] == 1)
        return toc[s:e]

    # Classes: level-2 entries of "Chapter 3: Character Classes". Level-3
    # entries under a class are its subclasses (spell lists and the
    # option lists below are skipped; they are not subclasses).
    not_subclass = ("Spell List", "Metamagic Options", "Eldritch Invocation Options")
    classes = []
    for lvl, title, page in chapter("Character Classes"):
        if lvl == 2:
            classes.append({"name": title, "page": page + 1, "pdf_page": page,
                            "subclasses": []})
        elif (lvl == 3 and classes
              and not any(x in title for x in not_subclass)):
            classes[-1]["subclasses"].append(
                {"name": title, "page": page + 1, "pdf_page": page})

    # Spells: level-4 entries of "Chapter 7: Spells", e.g.
    # "Fireball (Evocation 3)" or "Alarm (Abjuration 1) (R)".
    pat = re.compile(r"^(?P<name>.+?)\s*\((?P<school>[A-Z][a-z]+)\s+(?P<level>Cantrip|\d)"
                     r"(?:\s*\(?R\)?)?\)\s*(?:\(R\))?$")
    school_fix = {"Encahntment": "Enchantment", "Transumation": "Transmutation"}
    spells = []
    for lvl, title, page in chapter("Chapter 7"):
        if lvl != 4:
            continue
        m = pat.match(title)
        if not m:
            continue
        spells.append({
            "name": m.group("name"),
            "level": "Cantrip" if m.group("level") == "Cantrip" else int(m.group("level")),
            "school": school_fix.get(m.group("school"), m.group("school")),
            "ritual": bool(re.search(r"\(R\)", title)),
            "page": page + 1,
            "pdf_page": page,
        })
    # Check each spell name against its page text (PDF page = printed - 1).
    for s in spells:
        txt = doc[s["pdf_page"] - 1].get_text()
        s["match"] = round(name_score(s["name"], txt), 2)
    spells.sort(key=lambda s: s["name"].lower())
    return classes, spells


# ----------------------------------------------------------------- DMG part

# Printed Contents page (PDF page 7) of the Dungeon Master's Guide, in page
# order. (level, name, printed page): level 1 = chapter/appendix, 2 = section,
# 3/4 = subsections.
DMG_SECTIONS = [
    (1, "Chapter 1: The Basics", 4), (2, "What Does a DM Do?", 5),
    (2, "Things You Need", 6), (2, "Preparing a Session", 8),
    (2, "How to Run a Session", 9), (2, "Example of Play", 10),
    (2, "Every DM Is Unique", 13), (2, "Ensuring Fun for All", 15),
    (3, "Mutual Respect", 15), (3, "Respect for the Players", 17),
    (3, "Respect for the DM", 18),
    (1, "Chapter 2: Running the Game", 20), (2, "Know Your Players", 21),
    (2, "Group Size", 23), (2, "Multiple DMs", 25), (2, "Narration", 26),
    (2, "Resolving Outcomes", 27), (3, "Ability Checks", 27),
    (3, "Attack Rolls", 29), (3, "Saving Throws", 29),
    (3, "Difficulty Class", 29), (3, "Advantage and Disadvantage", 29),
    (3, "Consequences", 30), (3, "Improvising Damage", 30),
    (3, "Improvising Answers", 31), (2, "Running Social Interaction", 32),
    (3, "Roleplaying", 32), (3, "Attitude", 32),
    (2, "Running Exploration", 33), (3, "Using a Map", 33),
    (3, "Tracking Time", 34), (3, "Actions in Exploration", 34),
    (3, "Perception", 35), (3, "Travel", 36),
    (2, "Running Combat", 42), (3, "Rolling Initiative", 42),
    (3, "Tracking Initiative", 42), (3, "Tracking Monsters' Hit Points", 42),
    (3, "Using and Tracking Conditions", 43), (3, "Miniatures", 44),
    (3, "Tracking Position at Long Range", 45), (3, "Narration in Combat", 46),
    (3, "Keeping Combat Moving", 47), (3, "Adjusting Difficulty", 48),
    (3, "Fight or Flight", 48), (2, "Character Advancement", 48),
    (1, "Chapter 3: DM's Toolbox", 50), (2, "Alignment", 51),
    (2, "Chases", 52), (2, "Creating a Background", 55),
    (2, "Creating a Creature", 56), (2, "Creating a Magic Item", 58),
    (2, "Creating a Spell", 59), (2, "Curses and Magical Contagions", 60),
    (2, "Death", 62), (2, "Doors", 64), (2, "Dungeons", 65),
    (2, "Environmental Effects", 68), (2, "Fear and Mental Stress", 70),
    (2, "Firearms and Explosives", 72), (2, "Gods and Other Powers", 74),
    (2, "Hazards", 76), (2, "Marks of Prestige", 80), (2, "Mobs", 82),
    (2, "Nonplayer Characters", 84), (2, "Poison", 90), (2, "Renown", 92),
    (2, "Settlements", 93), (2, "Siege Equipment", 96),
    (2, "Supernatural Gifts", 98), (2, "Traps", 100),
    (1, "Chapter 4: Creating Adventures", 104),
    (2, "Step-by-Step Adventures", 105), (3, "Lay Out the Premise", 105),
    (4, "Adventure Premise", 105), (4, "Adventure Conflict", 106),
    (4, "Adventure Situations by Level", 106), (4, "Adventure Setting", 109),
    (3, "Draw In the Players", 110), (4, "Adventure Patrons", 110),
    (4, "Supernatural Hooks", 111), (4, "Happenstance Hooks", 111),
    (3, "Plan Encounters", 112), (4, "Character Objectives", 112),
    (4, "Keeping the Adventure Moving", 112), (4, "Something for Everyone", 113),
    (4, "Multiple Ways to Progress", 113),
    (4, "Social Interaction Encounters", 114),
    (4, "Exploration Encounters", 114), (4, "Combat Encounters", 114),
    (4, "Monster Behavior", 116), (4, "Encounter Pace and Tension", 118),
    (3, "Bring It to an End", 120), (4, "Denouement", 120),
    (2, "Adventure Rewards", 120), (2, "Adventure Examples", 122),
    (1, "Chapter 5: Creating Campaigns", 126),
    (2, "Step-by-Step Campaigns", 127), (2, "Your Campaign Journal", 127),
    (3, "Campaign Premise", 129), (4, "Campaign Characters", 129),
    (4, "Campaign Conflicts", 131), (4, "Flavors of Fantasy", 131),
    (4, "Campaign Setting", 136), (3, "Campaign Start", 137),
    (3, "Plan Adventures", 139), (4, "Episodes and Serials", 139),
    (4, "Getting Players Invested", 140), (4, "Time in the Campaign", 142),
    (2, "Ending a Campaign", 142), (3, "Greyhawk", 143),
    (4, "Important Names", 143), (4, "Greyhawk's Premise", 143),
    (4, "Free City of Greyhawk", 149), (4, "Greyhawk Gazetteer", 160),
    (1, "Chapter 6: Cosmology", 172), (2, "The Planes", 173),
    (2, "Planar Travel", 176), (2, "Planar Adventuring", 178),
    (2, "Tour of the Multiverse", 180),
    (1, "Chapter 7: Treasure", 212), (2, "Treasure Themes", 213),
    (2, "Coins", 213), (2, "Trade Bars", 213), (2, "Trade Goods", 213),
    (2, "Gemstones", 214), (2, "Art Objects", 215), (2, "Magic Items", 216),
    (3, "Magic Item Categories", 216), (3, "Magic Item Rarity", 217),
    (3, "Awarding Magic Items", 218), (3, "Activating a Magic Item", 218),
    (3, "\"The Next Dawn\"", 220), (3, "Cursed Items", 220),
    (3, "Magic Item Resilience", 220), (3, "Crafting Magic Items", 220),
    (3, "Magic Item Special Features", 222), (3, "Artifacts", 224),
    (3, "Sentient Magic Items", 226), (2, "Magic Items A-Z", 227),
    (2, "Random Magic Items", 326),
    (1, "Chapter 8: Bastions", 332), (2, "Gaining a Bastion", 333),
    (2, "Bastion Turns", 333), (2, "Bastion Map", 334),
    (2, "Basic Facilities", 335), (2, "Special Facilities", 335),
    (3, "Orders", 336), (2, "Bastion Events", 350),
    (2, "Fall of a Bastion", 352),
    (1, "Appendix A: Lore Glossary", 354), (1, "Appendix B: Maps", 365),
    (2, "Barrow Crypt", 365), (2, "Caravan Encampment", 366),
    (2, "Crossroads Village", 367), (2, "Dragon's Lair", 368),
    (2, "Dungeon Hideout", 369), (2, "Farmstead", 370), (2, "Keep", 371),
    (2, "Manor", 372), (2, "Mine", 373), (2, "Roadside Inn", 374),
    (2, "Ship", 375), (2, "Spooky House", 376),
    (2, "Underdark Warren", 377), (2, "Volcanic Caves", 378),
    (2, "Wizard's Tower", 379), (1, "Index", 380),
    (1, "Tracking Sheets", None), (2, "Game Expectations", 14),
    (2, "Travel Planner", 37), (2, "NPC Tracker", 87),
    (2, "Settlement Tracker", 95), (2, "Campaign Journal", 128),
    (2, "DM's Character Tracker", 130), (2, "Campaign Conflicts", 132),
    (2, "Magic Item Tracker", 219), (2, "Bastion Tracker", 353),
]

ITEM_TYPE_WORDS = ("Weapon", "Armor", "Shield", "Wondrous Item", "Potion",
                   "Ring", "Rod", "Staff", "Wand", "Scroll", "Rarity",
                   "Common", "Uncommon", "Rare", "Legendary", "Artifact",
                   "Varies")
SMALL_WORDS = {"a", "an", "and", "as", "at", "by", "for", "in", "of",
               "on", "or", "the", "to", "with"}


def dmg_item_cache():
    """OCR the Magic Items A-Z pages at 300 dpi and cache the text boxes."""
    import numpy as np
    import pymupdf
    from rapidocr_onnxruntime import RapidOCR

    cache = {}
    if os.path.exists(DMG_OCR_CACHE):
        cache = json.load(open(DMG_OCR_CACHE))
    missing = [p for p in DMG_ITEM_PAGES if str(p) not in cache]
    if missing:
        ocr = RapidOCR()
        doc = pymupdf.open(DMG_PDF)
        for p in missing:
            pix = doc[p - 1].get_pixmap(dpi=300)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n == 4:
                img = img[:, :, :3]
            res, _ = ocr(img)
            boxes = []
            for box, txt, _conf in (res or []):
                xs = [q[0] for q in box]
                ys = [q[1] for q in box]
                boxes.append({"x": float(min(xs)), "y": float(min(ys)),
                              "text": txt})
            cache[str(p)] = {"w": pix.width, "h": pix.height, "boxes": boxes}
        os.makedirs(OCR_DIR, exist_ok=True)
        json.dump(cache, open(DMG_OCR_CACHE, "w"))
    return cache


def looks_like_type_line(s):
    s = s.strip()
    return 0 < len(s) < 130 and s.startswith(ITEM_TYPE_WORDS)


def item_title(caps):
    """'BAG OF HOLDING' -> 'Bag of Holding'; keep +1, commas and apostrophes."""
    words = caps.split()
    out = []
    for i, w in enumerate(words):
        lw = w.lower()
        if not re.search(r"[A-Za-z]", lw):
            out.append(lw)
        elif i > 0 and lw.strip(",.") in SMALL_WORDS:
            out.append(lw)
        else:
            out.append(lw[:1].upper() + lw[1:])
    return " ".join(out)


def parse_dmg_items(cache):
    """Find magic item headings (ALL CAPS, followed by a type line)."""
    raw = []
    for p in DMG_ITEM_PAGES:
        rec = cache.get(str(p))
        if not rec:
            continue
        w = rec["w"]
        boxes = [b for b in rec["boxes"] if b["text"].strip()]
        for a, b in ((0, 0.49 * w), (0.49 * w, w)):
            col = sorted([x for x in boxes if a <= x["x"] < b],
                         key=lambda x: (x["y"], x["x"]))
            rows = []
            for x in col:
                if rows and abs(x["y"] - rows[-1]["y"]) <= 35:
                    rows[-1]["parts"].append(x)
                else:
                    rows.append({"y": x["y"], "parts": [x]})
            texts = [" ".join(q["text"].strip()
                              for q in sorted(r["parts"], key=lambda q: q["x"]))
                     for r in rows]
            i = 0
            while i < len(texts):
                txt = texts[i].strip().rstrip(" .")
                caps = (len(re.findall(r"[A-Za-z]", txt)) >= 3
                        and not re.search(r"[a-z]", txt))
                if not caps:
                    i += 1
                    continue
                j = i + 1
                # wrapped heading lines: parenthetical variant or more caps,
                # but never a type line
                while (j <= i + 2 and j < len(texts)
                       and not looks_like_type_line(texts[j])):
                    nxt = texts[j].strip().rstrip(" .")
                    if re.fullmatch(r"\([^)]*\)", nxt) or (
                            len(re.findall(r"[A-Za-z]", nxt)) >= 2
                            and not re.search(r"[a-z]", nxt)
                            and len(nxt) < 40 and not re.search(r"[,;]", nxt)):
                        txt += " " + nxt
                        j += 1
                    else:
                        break
                if any(looks_like_type_line(texts[k])
                       for k in range(j, min(j + 3, len(texts)))):
                    raw.append((p, txt))
                i = j
    items, seen = [], set()
    for p, txt in raw:
        name = item_title(txt)
        name = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()
        name = re.sub(r"\s+", " ", name)
        # OCR spacing fixes seen on the contents pages
        name = name.replace(" OfA ", " of a ")
        key = name.lower()
        if not name or key in seen:
            continue
        seen.add(key)
        items.append({"name": name, "page": p - DMG_PAGE_OFFSET,
                      "pdf_page": p})
    items.sort(key=lambda x: x["name"].lower())
    return items


def build_dmg():
    sections = [{"name": n, "level": lvl, "page": pg,
                 "pdf_page": (pg + DMG_PAGE_OFFSET) if pg is not None else None}
                for lvl, n, pg in DMG_SECTIONS]
    items = parse_dmg_items(dmg_item_cache())
    return sections, items


# ------------------------------------------------------------------ outputs

def write_json(monsters, classes, spells, low_monsters, low_spells,
               dmg_sections, dmg_items):
    data = {
        "generated": datetime.date.today().isoformat(),
        "note": "Page numbers: 'pdf_page' is the page in the PDF file (what a "
                "PDF viewer shows). 'book_page'/'page' is the page number "
                "printed in the book. For the Monster Manual, pdf_page = "
                "book_page + 3. For the Player's Handbook, pdf_page = "
                "page - 1. For the Dungeon Master's Guide, pdf_page = "
                "page + 4.",
        "monster_manual": {
            "file": "reference/Monster-Manual-2024.pdf",
            "count": len(monsters),
            "monsters": [{"name": m["name"], "book_page": m["book_page"],
                          "pdf_page": m["pdf_page"]} for m in monsters],
        },
        "players_handbook": {
            "file": "reference/Players-Handbook-2024.pdf",
            "count_classes": len(classes),
            "count_spells": len(spells),
            "classes": classes,
            "spells": [{"name": s["name"], "level": s["level"], "school": s["school"],
                        "ritual": s["ritual"], "page": s["page"],
                        "pdf_page": s["pdf_page"]} for s in spells],
        },
        "dungeon_masters_guide": {
            "file": "reference/Dungeon-Masters-Guide-2024.pdf",
            "count_sections": len(dmg_sections),
            "count_magic_items": len(dmg_items),
            "sections": dmg_sections,
            "magic_items": dmg_items,
        },
        "checks": {
            "monsters_low_match": [m["name"] for m in low_monsters],
            "spells_low_match": [s["name"] for s in low_spells],
        },
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")


def esc(s):
    return s.replace("|", "\\|")


def write_md(monsters, classes, spells, dmg_sections, dmg_items):
    L = []
    L.append("# D&D 2024 Reference Index")
    L.append("")
    L.append("Generated by `tools/build_index.py`. `reference/index.json` holds the same data in JSON.")
    L.append("")
    L.append("- Page numbers are the page numbers printed in the book.")
    L.append("- **PDF page** is the page in the PDF file (what a PDF viewer shows): Monster Manual = printed + 3, Player's Handbook = printed - 1, Dungeon Master's Guide = printed + 4.")
    L.append("")
    L.append("## Monster Manual 2024 - Monsters (%d)" % len(monsters))
    L.append("")
    L.append("Source: contents 'Index of Stat Blocks' on PDF pages 6-7.")
    L.append("")
    L.append("| Monster | Book page | PDF page |")
    L.append("|---|---:|---:|")
    for m in monsters:
        L.append("| %s | %d | %d |" % (esc(m["name"]), m["book_page"], m["pdf_page"]))
    L.append("")
    L.append("## Player's Handbook 2024 - Classes (%d)" % len(classes))
    L.append("")
    L.append("Source: printed Contents page and PDF bookmarks. Page numbers are printed book pages.")
    L.append("")
    L.append("| Class | Page | Subclasses (page) |")
    L.append("|---|---:|---|")
    for c in classes:
        subs = ", ".join("%s (%d)" % (esc(x["name"]), x["page"]) for x in c["subclasses"])
        L.append("| %s | %d | %s |" % (esc(c["name"]), c["page"], subs))
    L.append("")
    L.append("## Player's Handbook 2024 - Spells (%d)" % len(spells))
    L.append("")
    L.append("Source: PDF bookmarks. Page numbers are printed book pages. R = ritual.")
    L.append("")
    L.append("| Spell | Level | School | R | Page |")
    L.append("|---|---:|---|:-:|---:|")
    for s in spells:
        lvl = s["level"] if s["level"] == "Cantrip" else str(s["level"])
        L.append("| %s | %s | %s | %s | %d |" % (esc(s["name"]), lvl, s["school"],
                                                 "R" if s["ritual"] else "", s["page"]))
    L.append("")
    L.append("## Dungeon Master's Guide 2024 - Sections (%d)" % len(dmg_sections))
    L.append("")
    L.append("Source: printed Contents page (PDF page 7).")
    L.append("")
    L.append("| Section | Page | PDF page |")
    L.append("|---|---:|---:|")
    for s in dmg_sections:
        indent = "\u00a0\u00a0" * max(0, s["level"] - 1)
        pg = str(s["page"]) if s["page"] is not None else ""
        pdf = str(s["pdf_page"]) if s["pdf_page"] is not None else ""
        L.append("| %s%s | %s | %s |" % (indent, esc(s["name"]), pg, pdf))
    L.append("")
    L.append("## Dungeon Master's Guide 2024 - Magic Items (%d)" % len(dmg_items))
    L.append("")
    L.append("Source: 'Magic Items A-Z' headings (PDF pages 231-329).")
    L.append("")
    L.append("| Magic item | Page | PDF page |")
    L.append("|---|---:|---:|")
    for m in dmg_items:
        L.append("| %s | %d | %d |" % (esc(m["name"]), m["page"], m["pdf_page"]))
    L.append("")
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def main():
    monsters, low_monsters = build_monsters()
    classes, spells = build_phb()
    low_spells = [s for s in spells if s["match"] < 0.6]
    dmg_sections, dmg_items = build_dmg()
    write_json(monsters, classes, spells, low_monsters, low_spells,
               dmg_sections, dmg_items)
    write_md(monsters, classes, spells, dmg_sections, dmg_items)
    print("monsters:", len(monsters), "classes:", len(classes),
          "subclasses:", sum(len(c["subclasses"]) for c in classes), "spells:", len(spells),
          "dmg sections:", len(dmg_sections), "dmg magic items:", len(dmg_items))
    print("monster entries with low text match (%d):" % len(low_monsters),
          ", ".join("%s p%d (%.2f)" % (m["name"], m["pdf_page"], m["match"]) for m in low_monsters))
    print("spell entries with low text match (%d):" % len(low_spells),
          ", ".join(s["name"] for s in low_spells))


if __name__ == "__main__":
    main()
