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
If no name matches exactly, a fuzzy fallback shows the closest names, so a
small typo like "firebal" still finds Fireball.
"""
import argparse
import difflib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "reference", "index.json")
FUZZY_MIN = 0.75  # minimum similarity for a fuzzy match (0..1)


def fuzzy_score(query, text):
    """Best similarity of query to a same-length window of text (0..1)."""
    qn = re.sub(r"[^a-z0-9]+", " ", query.lower()).strip()
    tn = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
    if not qn or not tn:
        return 0.0
    if len(tn) <= len(qn):
        return difflib.SequenceMatcher(None, qn, tn).ratio()
    best = 0.0
    for i in range(len(tn) - len(qn) + 1):
        r = difflib.SequenceMatcher(None, qn, tn[i:i + len(qn)]).ratio()
        if r > best:
            best = r
    return best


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
    # Each entry: (names used for matching, output line).
    entries = []

    want = lambda *types: args.type is None or args.type in types

    if want("monster") and args.book in (None, "mm"):
        for m in mm.get("monsters", []):
            entries.append(([m["name"]],
                            "monster  %-34s %s  book p. %-3d PDF p. %d" %
                            (m["name"], mm.get("file", ""), m["book_page"], m["pdf_page"])))
    if want("class") and args.book in (None, "phb"):
        for c in phb.get("classes", []):
            entries.append(([c["name"]],
                            "class    %-34s %s  p. %-3d PDF p. %d" %
                            (c["name"], phb.get("file", ""), c["page"], c["pdf_page"])))
            for s in c["subclasses"]:
                entries.append(([s["name"]],
                                "subclass %-34s %s  p. %-3d PDF p. %d  (%s)" %
                                (s["name"], phb.get("file", ""), s["page"], s["pdf_page"], c["name"])))
    if want("spell") and args.book in (None, "phb"):
        for s in phb.get("spells", []):
            lvl = s["level"]
            entries.append(([s["name"]],
                            "spell    %-34s %s  p. %-3d PDF p. %-3d %s %s%s" %
                            (s["name"], phb.get("file", ""), s["page"], s["pdf_page"],
                             ("cantrip" if lvl == "Cantrip" else "level %d" % lvl),
                             s["school"], ", ritual" if s["ritual"] else "")))
    if want("section") and args.book in (None, "dmg"):
        for s in dmg.get("sections", []):
            pg = s["page"] if s["page"] is not None else "-"
            pdf = s["pdf_page"] if s["pdf_page"] is not None else "-"
            entries.append(([s["name"]],
                            "section  %-34s %s  p. %-3s PDF p. %s" %
                            (s["name"], dmg.get("file", ""), pg, pdf)))
    if want("item") and args.book in (None, "dmg"):
        for m in dmg.get("magic_items", []):
            # Match the book name, or any SRD alias, or a mix of the two.
            names = [m["name"]] + [str(a) for a in (m.get("aliases") or [])]
            entries.append((names,
                            "item     %-34s %s  p. %-3d PDF p. %d" %
                            (m["name"], dmg.get("file", ""), m["page"], m["pdf_page"])))

    exact = [line for names, line in entries
             if all(t in " | ".join(names).lower() for t in terms)]
    if exact:
        for line in exact:
            print(line)
        return

    # Fuzzy fallback: closest names to the whole query phrase.
    query = " ".join(terms)
    scored = []
    for names, line in entries:
        score = max(fuzzy_score(query, n) for n in names)
        if score >= FUZZY_MIN:
            scored.append((score, line))
    scored.sort(key=lambda x: -x[0])
    if scored:
        print("No exact matches. Closest fuzzy matches:")
        for _, line in scored:
            print(line)
    else:
        print("No matches.")


if __name__ == "__main__":
    main()
