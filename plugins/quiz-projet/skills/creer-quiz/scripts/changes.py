#!/usr/bin/env python3
"""Decrit ce qu'une branche ou une fonctionnalite a change : le point de depart d'un quiz cible.

Usage :
    python changes.py --root /chemin/du/projet --base main [--paths dossier ...] [--json]

    --base REF    la reference de comparaison (main, un tag, un commit). La comparaison part du point
                  ou la branche courante s'est detachee de REF, et inclut les modifications non commitees.
    --paths ...   restreint a ces fichiers ou dossiers (ex : le dossier de la fonctionnalite).

Affiche :
  - les fichiers modifies, ajoutes (A) ou supprimes (D) ;
  - les fonctions, classes et methodes AJOUTEES ou MODIFIEES (par rapport a la base) ;
  - les tests ajoutes ou modifies ;
  - pour chaque element modifie, ou il est UTILISE ailleurs dans le code (ce qui peut etre touche par le changement).

C'est la matiere des questions « qu'est-ce qui a change et pourquoi », « qu'est-ce qui pourrait casser »,
« ou est utilisee la nouvelle fonction » et des questions avant/apres (extraits `chemin:debut-fin@BASE`).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inventory as inv_mod  # noqa: E402
import usages as usages_mod  # noqa: E402


def names_at(root, path, ref, lang):
    """Noms des symboles d'un fichier a une version git (ensemble vide si le fichier n'existait pas)."""
    text = inv_mod.read_at(root, path, ref)
    if text is None:
        return None
    syms = inv_mod.python_symbols(text) if lang == "python" else inv_mod.regex_symbols(lang, text)
    return {s["name"] for s in syms}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--base", required=True, help="reference git de comparaison")
    ap.add_argument("--paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    inv = inv_mod.build(args.root, args.base, args.paths)
    base = inv_mod.merge_base(args.root, args.base)
    scope_files = inv["scope"]["files"]
    by_path = {f["path"]: f for f in inv["files"]}

    files, symbols, tests = [], [], []
    for path in scope_files:
        f = by_path.get(path)
        if f is None:
            continue
        existed = inv_mod.read_at(args.root, path, base) is not None
        files.append({"path": path, "status": "M" if existed else "A", "kind": f["kind"], "lines": f["lines"]})
        before = names_at(args.root, path, base, f["lang"]) if (f["lang"] and existed) else set()
        for it in inv["items"]:
            if it["path"] != path or not it.get("in_scope"):
                continue
            if it["kind"] in ("class", "function", "method"):
                symbols.append({"id": it["id"], "name": it["name"], "kind": it["kind"], "path": path,
                                "line": it["line"], "status": "modifie" if (before is not None and it["name"] in before) else "ajoute"})
            elif it["kind"] == "test":
                tests.append({"id": it["id"], "name": it["name"], "path": path, "line": it["line"],
                              "status": "modifie" if (before is not None and it["name"] in before) else "ajoute"})
    # fichiers supprimes
    code, out = inv_mod.git(args.root, "diff", "--relative", "--name-only", "--diff-filter=D", base)
    for path in out.split("\n"):
        if path and (not args.paths or inv_mod.in_paths(path, args.paths)):
            files.append({"path": path, "status": "D", "kind": inv_mod.classify(path), "lines": 0})

    impacted = {}
    for sy in symbols:
        short = sy["name"].split(".")[-1]
        if short.startswith("__") or len(short) < 4:
            continue
        _, uses = usages_mod.find_usages(args.root, short, include_tests=False)
        uses = [(p, ln, t) for p, ln, t in uses if p != sy["path"]]
        if uses:
            impacted[sy["id"]] = [{"path": p, "line": ln, "text": t[:90]} for p, ln, t in uses[:6]]

    result = {"base": args.base, "merge_base": base, "files": files, "symbols": symbols, "tests": tests, "impacted": impacted}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return
    print(f"CHANGEMENTS depuis {args.base} (point de depart : {base[:10]})" + (f", dans {', '.join(args.paths)}" if args.paths else ""))
    print(f"\nFichiers ({len(files)}) :")
    for f in files:
        print(f"  {f['status']}  {f['path']}   ({f['kind']}, {f['lines']} lignes)")
    print(f"\nFonctions, classes, methodes touchees ({len(symbols)}) :")
    for sy in symbols:
        print(f"  {sy['status']:8s} {sy['kind']:9s} {sy['name']}   {sy['path']}:{sy['line']}   covers: {sy['id']}")
    print(f"\nTests ajoutes ou modifies ({len(tests)}) :")
    for t in tests:
        print(f"  {t['status']:8s} {t['name']}   {t['path']}:{t['line']}")
    if impacted:
        print("\nOU CE CODE EST UTILISE (a verifier, questions « qu'est-ce qui pourrait casser ») :")
        for sid, uses in impacted.items():
            print(f"  {sid.split('::')[-1]}")
            for u in uses:
                print(f"     {u['path']}:{u['line']}   {u['text']}")
    print("\nAvant/apres : pour montrer l'ancienne version d'un extrait, ecris  chemin:debut-fin@" + args.base)


if __name__ == "__main__":
    main()
