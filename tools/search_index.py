#!/usr/bin/env python3
"""Search reference/index.json.

Usage:
  python3 tools/search_index.py quaggoth
  python3 tools/search_index.py fireball
  python3 tools/search_index.py magic --type spell
  python3 tools/search_index.py dragon --book mm
  python3 tools/search_index.py healing --book phb --type spell
  python3 tools/search_index.py bag of holding --book dmg
  python3 tools/search_index.py efficient quiver --book dmg
  python3 tools/search_index.py bastion --book dmg --type section
All search terms must match (case-insensitive substring of the name).
DMG magic items also match their aliases (SRD names that differ from the
book name), so "efficient quiver" finds Quiver of Ehlonna and "dragon orb"
finds Orb of Dragonkind. The book name is printed in the result.
"""
import argparse
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "reference", "index.json")


def main():
    ap = argparse.ArgumentParser(description="Search the D&D 2024 reference index.")
    ap.add_argument("terms", nargs="+", help="words to find in a name (all must match)")
    ap.add_argument("--book", choices=["mm", "phb", "dmg"], help="limit to Monster Manual (mm), Player's Handbook (phb) or Dungeon Master's Guide (dmg)")
    ap.add_argument("--type", choices=["monster", "class", "spell", "section", "item"], help="limit to one entry type")
    args = ap.parse_args()

    data = json.load(open(INDEX, encoding="utf-8"))
    mm = data.get("monster_manual", {})
    phb = data.get("players_handbook", {})
    dmg = data.get("dungeon_masters_guide", {})
    terms = [t.lower() for t in args.terms]
    hits = 0

    def show(ok, line):
        nonlocal hits
        if ok:
            hits += 1
            print(line)

    want = lambda *types: args.type is None or args.type in types

    if want("monster") and args.book in (None, "mm"):
        for m in mm.get("monsters", []):
            name = m["name"].lower()
            show(all(t in name for t in terms),
                 "monster  %-34s %s  book p. %-3d PDF p. %d" %
                 (m["name"], mm.get("file", ""), m["book_page"], m["pdf_page"]))
    if want("class") and args.book in (None, "phb"):
        for c in phb.get("classes", []):
            name = c["name"].lower()
            show(all(t in name for t in terms),
                 "class    %-34s %s  p. %-3d PDF p. %d" %
                                      (c["name"], phb.get("file", ""), c["page"], c["pdf_page"]))
            for s in c["subclasses"]:
                sname = s["name"].lower()
                show(all(t in sname for t in terms),
                     "subclass %-34s %s  p. %-3d PDF p. %d  (%s)" %
                     (s["name"], phb.get("file", ""), s["page"], s["pdf_page"], c["name"]))
    if want("spell") and args.book in (None, "phb"):
        for s in phb.get("spells", []):
            name = s["name"].lower()
            lvl = s["level"]
            show(all(t in name for t in terms),
                 "spell    %-34s %s  p. %-3d PDF p. %-3d %s %s%s" %
                 (s["name"], phb.get("file", ""), s["page"], s["pdf_page"], ("cantrip" if lvl == "Cantrip" else "level %d" % lvl),
                  s["school"], ", ritual" if s["ritual"] else ""))
    if want("section") and args.book in (None, "dmg"):
        for s in dmg.get("sections", []):
            name = s["name"].lower()
            if all(t in name for t in terms):
                pg = s["page"] if s["page"] is not None else "-"
                pdf = s["pdf_page"] if s["pdf_page"] is not None else "-"
                show(True, "section  %-34s %s  p. %-3s PDF p. %s" %
                     (s["name"], dmg.get("file", ""), pg, pdf))
    if want("item") and args.book in (None, "dmg"):
        for m in dmg.get("magic_items", []):
            # Match the book name, or any SRD alias, or a mix of the two.
            text = " | ".join([m["name"]] + [str(a) for a in (m.get("aliases") or [])]).lower()
            show(all(t in text for t in terms),
                 "item     %-34s %s  p. %-3d PDF p. %d" %
                 (m["name"], dmg.get("file", ""), m["page"], m["pdf_page"]))
    if hits == 0:
        print("No matches.")


if __name__ == "__main__":
    main()
