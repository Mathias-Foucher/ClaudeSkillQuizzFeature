#!/usr/bin/env python3
"""Assemble la page HTML du quiz (un seul fichier, sans dependance externe sauf les polices).

Usage :
    python build_quiz.py --quiz quiz.json --root /chemin/du/projet --out quiz.html \
        [--fiche fiche.html] [--labo-html labo.html] [--labo-js labo.js] [--css extra.css]

- Les extraits de code montres apres chaque reponse sont lus directement dans les
  fichiers du projet (champ "show" des questions) : ils sont donc toujours exacts.
- Sans "show", une question qui a un "src" montre la fonction concernee.
- Lancer check_quiz.py AVANT : build_quiz.py ne verifie pas le contenu du quiz.
"""

import argparse
import json
import os
import re
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inventory as inv_mod  # noqa: E402

TEMPLATE = os.path.join(HERE, "..", "assets", "template.html")
MAX_LINES = 40
MAX_SNIPPETS = 3


def read_file(path):
    """Lit un fichier texte ou quitte avec un message clair."""
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        sys.exit(f"Impossible de lire {path} : {e}")


def extract(root, path, start, end, rev=None):
    """Extrait les lignes start..end (1 = premiere ligne) d'un fichier du projet (version courante ou rev)."""
    if rev:
        text = inv_mod.read_at(root, path, rev)
        if text is None:
            sys.exit(f"Fichier introuvable a la version {rev} : {path}")
    else:
        text = read_file(os.path.join(root, path))
    lines = text.split("\n")
    start = max(1, start)
    end = min(len(lines), end)
    chunk = "\n".join(lines[start - 1:end]).rstrip()
    out = {"file": path, "start": start, "code": textwrap.dedent(chunk)}
    if rev:
        out["rev"] = rev
    return out


def window_for(inventory, path, line):
    """Choisit les lignes a montrer autour de `line` : la fonction ou classe qui la contient."""
    best = None
    for f in inventory["files"]:
        if f["path"] != path:
            continue
        for s in f["symbols"]:
            end = s["end"] or s["line"] + 11
            if s["line"] <= line <= end and (best is None or s["line"] >= best[0]):
                best = (s["line"], end)
    if best:
        return best[0], min(best[1], best[0] + MAX_LINES - 1)
    return line, line + 11


def snippets_for(q, root, inventory):
    """Liste des extraits a afficher pour une question."""
    refs = list(q.get("show") or [])
    if not refs and q.get("src") and not q.get("general"):
        refs = [q["src"]]
    out = []
    for ref in refs[:MAX_SNIPPETS]:
        rev = None
        if "@" in ref:
            ref, rev = ref.rsplit("@", 1)
        m = re.match(r"^(.+?)(?::(\d+)(?:-(\d+))?)?$", ref)
        path = m.group(1)
        if not rev and not os.path.isfile(os.path.join(root, path)):
            sys.exit(f"Question {q.get('id')} : fichier introuvable pour show/src {ref!r}")
        if m.group(2) and m.group(3):
            start, end = int(m.group(2)), int(m.group(3))
        elif m.group(2):
            start, end = (int(m.group(2)), int(m.group(2)) + 11) if rev else window_for(inventory, path, int(m.group(2)))
        else:
            start, end = 1, 20
        out.append(extract(root, path, start, min(end, start + MAX_LINES - 1), rev))
    return out


def js_json(data):
    """JSON sur de a mettre dans une balise <script>."""
    text = json.dumps(data, ensure_ascii=False)
    return text.replace("</", "<\\/").replace("<!--", "<\\!--").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def panel(name, title, html):
    """Enveloppe un contenu dans un onglet."""
    return (f'<section id="panel-{name}" data-panel data-title="{title}" role="tabpanel" '
            f'aria-labelledby="tab-{name}"{"" if name == "fiche" else " hidden"}>\n{html}\n</section>\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quiz", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fiche", help="fichier HTML : contenu de l'onglet « Fiche du projet »")
    ap.add_argument("--labo-html", help="fichier HTML : contenu de l'onglet « Labo »")
    ap.add_argument("--labo-js", help="fichier JS du labo (insere tel quel dans la page)")
    ap.add_argument("--css", help="fichier CSS supplementaire (fiche et labo)")
    args = ap.parse_args()

    quiz = json.loads(read_file(args.quiz))
    project = quiz.get("project", {})
    for key in ("name", "slug"):
        if not project.get(key):
            sys.exit(f"quiz.json : project.{key} est obligatoire.")
    inventory = inv_mod.build(args.root)

    data = {"project": project, "categories": quiz["categories"], "questions": []}
    for q in quiz["questions"]:
        item = {k: v for k, v in q.items() if k not in ("covers", "verify", "show", "general")}
        item["snippets"] = snippets_for(q, args.root, inventory)
        data["questions"].append(item)

    panels = ""
    if args.fiche:
        panels += panel("fiche", "Fiche du projet", read_file(args.fiche))
    if args.labo_html:
        panels += panel("labo", "Labo", read_file(args.labo_html))
    panels += panel("quiz", "Quiz", '<div id="quiz-start"></div><div id="quiz-run" hidden></div><div id="quiz-end" hidden></div>')

    html = read_file(TEMPLATE)
    html = html.replace("__NAME__", project["name"]).replace("__TAGLINE__", project.get("tagline", ""))
    label = project.get("scope_label", "")
    html = html.replace("<!--__SCOPE__-->", f'<p class="scope-label">{label}</p>' if label else "")
    html = html.replace("<!--__PANELS__-->", panels)
    html = html.replace("/*__QUIZ_DATA__*/", "const QUIZ = " + js_json(data) + ";")
    html = html.replace("/*__EXTRA_CSS__*/", read_file(args.css) if args.css else "")
    html = html.replace("/*__LABO_JS__*/", read_file(args.labo_js) if args.labo_js else "")

    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)
    n_snip = sum(1 for q in data["questions"] if q["snippets"])
    print(f"Ecrit : {args.out} ({len(html) // 1024} Ko) | {len(data['questions'])} questions, "
          f"{n_snip} avec du code du projet | onglets : "
          + ", ".join(t for t, on in (("fiche", args.fiche), ("labo", args.labo_html), ("quiz", True)) if on))


if __name__ == "__main__":
    main()
