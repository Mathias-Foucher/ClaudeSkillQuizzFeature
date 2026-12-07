#!/usr/bin/env python3
"""Casse volontairement le code d'un projet et regarde quels tests echouent.

C'est la seule facon honnete de repondre a « quel test detecte cette erreur ? » dans une
question de quiz : on ne devine pas, on le mesure. Le projet d'origine n'est JAMAIS modifie
(travail sur une copie temporaire).

Usage :
    python mutate.py --root PROJET --file chemin/fichier.py --old "texte exact" --new "remplacement" \
        --cmd "python -m pytest -q" [--report names|count|detected|tail]

    --report names     noms des tests en echec, tries, un par ligne (defaut)
    --report count     nombre de tests en echec
    --report detected  DETECTEE ou NON DETECTEE
    --report tail      fin de la sortie de la commande

Ou plusieurs changements d'un coup :  --batch mutations.json
    [{"file": "...", "old": "...", "new": "...", "label": "..."}, ...]
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

IGNORE = shutil.ignore_patterns(".git", "node_modules", "venv", ".venv", "__pycache__", "*.pyc",
                                ".pytest_cache", ".ruff_cache", "htmlcov", "docs", ".coverage", ".idea")


def run_once(root, file, old, new, cmd, timeout):
    """Applique un changement sur une copie, lance les tests, renvoie (code, sortie)."""
    tmp = tempfile.mkdtemp(prefix="mutation_")
    try:
        work = os.path.join(tmp, "p")
        shutil.copytree(root, work, ignore=IGNORE)
        target = os.path.join(work, file)
        if not os.path.isfile(target):
            sys.exit(f"Fichier introuvable dans le projet : {file}")
        with open(target, encoding="utf-8") as f:
            text = f.read()
        if text.count(old) != 1:
            sys.exit(f"Le texte a remplacer doit apparaitre exactement 1 fois dans {file} (trouve {text.count(old)} fois) : {old[:60]!r}")
        with open(target, "w", encoding="utf-8") as f:
            f.write(text.replace(old, new))
        # PYTHONDONTWRITEBYTECODE : un ancien .pyc de meme taille et de meme seconde fausserait le resultat
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        try:
            res = subprocess.run(cmd, shell=True, cwd=work, capture_output=True, text=True, timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            return 124, "delai depasse"
        return res.returncode, res.stdout + res.stderr
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def failed_tests(output):
    """Noms des tests en echec (format pytest, jest/mocha, go, junit simplifies)."""
    names = set(re.findall(r"^FAILED\s+(\S+?)(?:\s+-|\s*$)", output, re.M))
    names |= set(re.findall(r"^--- FAIL:\s+(\S+)", output, re.M))
    names |= set(re.findall(r"^\s*[x✕×]\s+(.+?)(?:\s+\(\d+\s*ms\))?$", output, re.M))
    return sorted(names)


def report(kind, code, output):
    """Affiche le resultat selon --report."""
    names = failed_tests(output)
    if kind == "names":
        print("\n".join(names))
    elif kind == "count":
        print(len(names))
    elif kind == "detected":
        print("DETECTEE" if code != 0 else "NON DETECTEE")
    else:
        print("\n".join(output.strip().split("\n")[-15:]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--file")
    ap.add_argument("--old")
    ap.add_argument("--new")
    ap.add_argument("--batch", help="fichier JSON de plusieurs mutations")
    ap.add_argument("--cmd", required=True, help="commande de test, lancee dans la copie")
    ap.add_argument("--report", default="names", choices=["names", "count", "detected", "tail"])
    ap.add_argument("--timeout", type=int, default=300)
    args = ap.parse_args()

    if args.batch:
        with open(args.batch, encoding="utf-8") as f:
            muts = json.load(f)
        detected = 0
        for m in muts:
            code, out = run_once(args.root, m["file"], m["old"], m["new"], args.cmd, args.timeout)
            names = failed_tests(out)
            ok = code != 0
            detected += ok
            print(("DETECTEE     " if ok else "NON DETECTEE ") + f"- {m.get('label', m['file'])}"
                  + (f"  ({len(names)} test(s) en echec)" if ok else ""))
        print(f"\n{detected}/{len(muts)} mutations detectees")
        sys.exit(0 if detected == len(muts) else 1)

    if not (args.file and args.old is not None and args.new is not None):
        sys.exit("Donne --file, --old et --new (ou --batch).")
    code, out = run_once(args.root, args.file, args.old, args.new, args.cmd, args.timeout)
    report(args.report, code, out)


if __name__ == "__main__":
    main()
