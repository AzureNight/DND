"""Build tools/dmg_magic_items.json from matched SRD names + reviewed leftovers.

Input: tools/dmg_item_matches.json ("found": SRD item name -> PDF page), made
by matching the 'Magic Items A-Z' heading OCR to the SRD item list. Only its
"found" map is used.
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "dmg_item_matches.json")
OUT = os.path.join(ROOT, "tools", "dmg_magic_items.json")
OFFSET = 4

# SRD name -> name printed in the 2024 Dungeon Master's Guide.
PRINTED = {
    "Instant Fortress": "Daern's Instant Fortress",
    "Iron Bands": "Iron Bands of Bilarro",
    "Feather Token": "Quaal's Feather Token",
    "Marvelous Pigments": "Nolzur's Marvelous Pigments",
    "Dragon Orb": "Orb of Dragonkind",
    "Mysterious Deck": "Deck of Many Things",
}
# Matched page is the page of an illustration caption, not the heading.
PAGE_FIX = {"Javelin of Lightning": 279}
# SRD names the book prints as one entry or not as a separate entry.
SKIP_SRD = {
    "Silver Horn of Valhalla", "Brass Horn of Valhalla",
    "Bronze Horn of Valhalla", "Iron Horn of Valhalla",
    "Wand of the War Mage",
}
# Items printed in the book that are not in the SRD list, or whose heading
# OCR missed. Checked by eye. name -> PDF page.
MANUAL = {
    "Adamantine Weapon": 231, "Alchemy Jug": 231,
    "Apparatus of Kwalish": 233, "Armor of Gleaming": 234,
    "Armor, +1, +2, or +3": 234, "Axe of the Dwarvish Lords": 235,
    "Baba Yaga's Dancing Broom": 236, "Bead of Refreshment": 239,
    "Blackrazor": 240, "Book of Exalted Deeds": 241,
    "Book of Vile Darkness": 242, "Boots of False Tracks": 243,
    "Candle of the Deep": 246, "Cap of Water Breathing": 246,
    "Cast-Off Armor": 247, "Cauldron of Rebirth": 247,
    "Charlatan's Die": 247, "Cloak of Billowing": 248,
    "Cloak of Many Fashions": 249, "Cloak of the Manta Ray": 249,
    "Clockwork Amulet": 249, "Clothes of Mending": 249,
    "Cube of Summoning": 251, "Darkshard Amulet": 252,
    "Deck of Many Things": 254, "Demonomicon of Iggwilv": 256,
    "Driftglobe": 258, "Dread Helm": 258, "Ear Horn of Hearing": 260,
    "Efreeti Chain": 261, "Enduring Spellbook": 261,
    "Enspelled Armor": 262, "Enspelled Staff": 262, "Enspelled Weapon": 262,
    "Ersatz Eye": 263, "Executioner's Axe": 263,
    "Eye and Hand of Vecna": 263, "Hag Eye": 269,
    "Hat of Vermin": 271, "Hat of Wizardry": 271,
    "Helm of Telepathy": 272, "Heward's Handy Spice Pouch": 273,
    "Horn of Silent Alarm": 274,
    "Horn of Valhalla": 274, "Instrument of Illusions": 275,
    "Instrument of Scribing": 275, "Instrument of the Bards": 276,
    "Keoghtom's Ointment": 279, "Lock of Trickery": 279,
    "Lute of Thunderous Thumping": 279,
    "Manual of Quickness of Action": 282, "Mariner's Armor": 282,
    "Moon-Touched Sword": 284, "Moonblade": 283, "Mystery Key": 284,
    "Nature's Mantle": 284, "Orb of Direction": 287,
    "Orb of Dragonkind": 287, "Orb of Time": 288,
    "Perfume of Bewitching": 288, "Pipe of Smoke Monsters": 289,
    "Pole of Angling": 290, "Pole of Collapsing": 290,
    "Pot of Awakening": 293, "Potion of Comprehension": 291,
    "Potion of Fire Breath": 291, "Potion of Greater Invisibility": 292,
    "Potion of Pugilism": 293, "Prosthetic Limb": 294,
    "Quiver of Ehlonna": 295, "Rival Coin": 300,
    "Rod of the Pact Keeper": 305, "Rope of Mending": 306,
    "Ruby of the War Mage": 306, "Saddle of the Cavalier": 306,
    "Scroll of Protection": 306, "Scroll of Titan Summoning": 307,
    "Shield of Expression": 307, "Silvered Weapon": 308,
    "Smoldering Armor": 309, "Spirit Board": 310,
    "Staff of Adornment": 310, "Staff of Birdcalls": 311,
    "Staff of Flowers": 312, "Staff of Frost": 312, "Staff of the Adder": 313,
    "Staff of the Magi": 314, "Staff of Thunder and Lightning": 315,
    "Sword of Answering": 317, "Sword of Kas": 317, "Sword of Vengeance": 318,
    "Sylvan Talon": 318, "Talking Doll": 319, "Talisman of Ultimate Evil": 319,
    "Tankard of Sobriety": 319, "Tentacle Rod": 320,
    "Tome of the Stilled Tongue": 321, "Veteran's Cane": 322,
    "Walloping Ammunition": 322, "Wand of Conducting": 323,
    "Wand of Orcus": 324, "Wand of Pyrotechnics": 325, "Wave": 327,
    "Whelm": 328, "Wraps of Unarmed Power": 329,
}
# Book item name -> other names the same item is known by (2024 SRD names
# that use different words), so a search for the SRD name finds the item.
ALIASES = {
    "Apparatus of Kwalish": ["Apparatus of the Crab"],
    "Deck of Many Things": ["Mysterious Deck"],
    "Orb of Dragonkind": ["Dragon Orb"],
    "Quiver of Ehlonna": ["Efficient Quiver"],
}


def main():
    m = json.load(open(SRC, encoding="utf-8"))
    found = m["found"]
    items = {}
    for name, pdf in found.items():
        if name in SKIP_SRD:
            continue
        items[PRINTED.get(name, name)] = PAGE_FIX.get(name, pdf)
    for name, pdf in MANUAL.items():
        if name in items and items[name] != pdf:
            raise SystemExit("conflict %s: %s vs %s" % (name, items[name], pdf))
        items[name] = pdf
    for name in ALIASES:
        if name not in items:
            raise SystemExit("alias for unknown item %s" % name)
    out = []
    for n, p in sorted(items.items(), key=lambda kv: kv[0].lower()):
        x = {"name": n, "page": p - OFFSET, "pdf_page": p}
        if n in ALIASES:
            x["aliases"] = list(ALIASES[n])
        out.append(x)
    for x in out:
        assert x["page"] + OFFSET == x["pdf_page"] and 227 <= x["page"] <= 325, x
    json.dump(out, open(OUT, "w", encoding="utf-8"), indent=1)
    open(OUT, "a").write("\n")
    print("items:", len(out))


if __name__ == "__main__":
    main()
