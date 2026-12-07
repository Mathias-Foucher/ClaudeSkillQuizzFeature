#!/usr/bin/env python3
"""Retrouve ou un nom (fonction, classe, constante...) est DEFINI et ou il est UTILISE.

Pour qu'une question montre le code utile, il faut presque toujours deux extraits :
la definition, et un endroit ou on s'en sert. Cet outil les donne tout prets.

Usage :
    python usages.py --root /chemin/du/projet --name lire_points [--tests] [--refs]

    --tests   inclut aussi les fichiers de test (par defaut : code de production seulement)
    --refs    affiche des references pretes pour le champ "show" (fichier:debut-fin)
"""

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inventory as inv_mod  # noqa: E402

DEF_WORDS = re.compile(r"^\s*(?:export\s+)?(?:async\s+)?(?:def|class|function|fun|func|fn|struct|enum|interface|trait|type|const|let|var)\b")


def find_usages(root, name, include_tests=False, limit=12):
    """Renvoie (definitions, usages) sous forme de listes de (chemin, ligne, texte)."""
    pattern = re.compile(r"(?<![\w])" + re.escape(name) + r"(?![\w])")
    defs, uses = [], []
    for path in inv_mod.list_files(root):
        kind = inv_mod.classify(path)
        if kind not in ("source", "test") or (kind == "test" and not include_tests):
            continue
        text = inv_mod.read(root, path)
        if text is None:
            continue
        for i, line in enumerate(text.split("\n"), 1):
            if not pattern.search(line):
                continue
            stripped = line.strip()
            if stripped.startswith(("import ", "from ", "#", "//", "*", "using ", "package ")):
                continue
            is_def = bool(DEF_WORDS.match(line)) and bool(re.search(r"(def|class|function|fun|func|fn|struct|enum|interface|trait|type)\s+\*?" + re.escape(name) + r"\b", line))
            (defs if is_def else uses).append((path, i, stripped))
    return defs[:limit], uses[:limit]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--tests", action="store_true")
    ap.add_argument("--refs", action="store_true")
    args = ap.parse_args()
    defs, uses = find_usages(args.root, args.name, args.tests)
    print(f"DEFINITION de {args.name} :" if defs else f"Aucune definition trouvee pour {args.name}.")
    for p, i, t in defs:
        print(f"  {p}:{i}   {t[:90]}")
    print(f"UTILISATIONS ({len(uses)}) :" if uses else "Aucune utilisation trouvee (code mort ? point d'entree ?).")
    for p, i, t in uses:
        ref = f"   -> show: {p}:{max(1, i - 1)}-{i + 2}" if args.refs else ""
        print(f"  {p}:{i}   {t[:90]}{ref}")


if __name__ == "__main__":
    main()
