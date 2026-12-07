#!/usr/bin/env python3
"""Verifie un quiz (quiz.json) : qualite des questions + couverture du projet.

Usage :
    python check_quiz.py --quiz quiz.json --root /chemin/du/projet [--json] [--explicit-only]

Code de sortie : 0 = tout est bon, 1 = erreurs dans les questions,
2 = couverture insuffisante (les seuils sont modifiables par options).

Types de questions : qcm (choix multiple), vf (vrai/faux), trou (code a trous),
saisie (reponse a ecrire), ordre (remettre des etapes dans l'ordre).

Un element du projet est "couvert" quand une question le cite dans son champ "covers"
(identifiant de l'inventaire) ou, sans --explicit-only, quand son nom apparait dans
le texte de la question, de ses reponses, de son code ou de son explication.
"""

import argparse
import difflib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inventory as inv_mod  # noqa: E402

LEVELS = (1, 2, 3)
TYPES = ("qcm", "vf", "trou", "saisie", "ordre")
ACTIVE_TYPES = ("trou", "saisie", "ordre")
MAX_SHOW_LINES = 40
BLANK = re.compile(r"___(\d+)___")
GENERIC_NAMES = {"main", "init", "test", "run", "get", "set", "app", "data", "name", "list", "help", "build", "lint", "doc", "docs"}


def norm_ws(text):
    """Supprime les espaces pour comparer des extraits de code."""
    return re.sub(r"\s+", "", text)


def norm_route(text):
    """Remplace {x} et <x> par {} pour comparer des routes."""
    return re.sub(r"[{<][^}>]*[}>]", "{}", text)


def q_text(q):
    """Tout le texte d'une question (pour la detection des mentions)."""
    extra = [str(o) for o in q.get("options", [])] + [str(i) for i in q.get("items", [])]
    for b in q.get("blanks", []) or []:
        extra += [str(o) for o in b.get("options", [])]
    extra += [str(a) for a in q.get("answers", [])]
    return "\n".join([q.get("q", ""), q.get("code", "") or "", q.get("why", "") or ""] + extra)


def distinctive(name):
    """Un nom est assez distinctif pour une detection automatique."""
    if name.lower() in GENERIC_NAMES:
        return False
    return len(name) >= 5 or "_" in name or re.search(r"[a-z][A-Z]", name) is not None


def mentions(item, text, text_routes):
    """Vrai si le texte parle de cet element."""
    kind, name = item["kind"], item["name"]
    short = name.split(".")[-1]
    if kind in ("file", "test_file"):
        stem = os.path.splitext(os.path.basename(item["path"]))[0]
        if os.path.basename(item["path"]) in text or item["path"] in text:
            return True
        return distinctive(stem) and re.search(r"(?<![\w])" + re.escape(stem) + r"(?![\w])", text) is not None
    if kind in ("class", "function", "method", "inner"):
        if not distinctive(short):
            return False
        return re.search(r"(?<![\w])" + re.escape(short) + r"(?![\w])", text) is not None
    if kind == "route":
        return norm_route(name.split(" ", 1)[1]) in text_routes
    if kind == "target":
        return re.search(r"(?<![\w])(make|npm run|yarn|pnpm|gradle|mvn)\s+" + re.escape(name) + r"(?![\w])", text) is not None
    if kind == "test":
        return distinctive(short) and short in text
    return False


def load_json(path):
    """Charge un JSON ou quitte avec un message clair."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        sys.exit(f"Impossible de lire {path} : {e}")


def parse_ref(ref):
    """Decoupe "chemin:12-20@main" en (chemin, debut, fin, version). Sans numero : debut/fin = None.
    Le suffixe @version (branche, tag, commit) designe l'ancienne version du fichier (avant/apres)."""
    rev = None
    if "@" in ref:
        ref, rev = ref.rsplit("@", 1)
    m = re.match(r"^(.+?)(?::(\d+)(?:-(\d+))?)?$", ref)
    start = int(m.group(2)) if m.group(2) else None
    end = int(m.group(3)) if m.group(3) else start
    return m.group(1), start, end, rev


def check_options(tag, opts, errors, warnings, what="options", allow=()):
    """Controles communs a une liste de choix. allow=("similar",) autorise des choix proches volontaires."""
    if len({str(o).strip().lower() for o in opts}) != len(opts):
        errors.append(f"{tag} {what} en double.")
    if any(not str(o).strip() for o in opts):
        errors.append(f"{tag} {what} vide.")
    for o in opts:
        if re.search(r"toutes les (reponses|réponses)|aucune de ces|all of the above|none of the above", str(o), re.I):
            warnings.append(f"{tag} evite « toutes / aucune de ces reponses » : c'est un indice, pas un test.")
    for i in range(len(opts)):
        for j in range(i + 1, len(opts)):
            a, b = str(opts[i]), str(opts[j])
            if re.sub(r"\d+", "#", a) == re.sub(r"\d+", "#", b):
                continue  # des valeurs numeriques differentes sont des choix legitimes
            if "similar" not in allow and difflib.SequenceMatcher(None, a, b).ratio() > 0.9 and len(a) > 12:
                warnings.append(f"{tag} deux {what} presque identiques : {str(opts[i])[:40]!r} / {str(opts[j])[:40]!r}.")


def check_questions(quiz, inventory, root, errors, warnings, run_verify=False):
    """Controles de qualite question par question."""
    cats = {c["id"] for c in quiz.get("categories", [])}
    ids = {}
    known = {i["id"] for i in inventory["items"]}
    files = {f["path"] for f in inventory["files"]}
    file_text = {}
    scoped = bool(inventory.get("scope"))
    scope_files = set((inventory.get("scope") or {}).get("files", []))

    def get_text(path, rev=None):
        """Texte d'un fichier (version courante, ou ancienne version si rev est donne). None si absent."""
        key = (path, rev)
        if key not in file_text:
            file_text[key] = inv_mod.read_at(root, path, rev) if rev else (inv_mod.read(root, path) or "")
        return file_text[key]

    all_norm = {}

    def exists_in_project(code, preferred=None, rev=None):
        """Renvoie (trouve_dans_preferred, trouve_quelque_part)."""
        target = norm_ws(code)
        in_pref = bool(preferred) and target in norm_ws(get_text(preferred, rev) or "")
        if rev:
            return in_pref, in_pref
        if in_pref:
            return True, True
        if not all_norm:
            for pth in files:
                all_norm[pth] = norm_ws(get_text(pth))
        return False, any(target in t for t in all_norm.values())

    qs = quiz.get("questions", [])
    if not qs:
        errors.append("Le quiz ne contient aucune question.")
    verify_jobs = []
    outside = []
    for n, q in enumerate(qs, 1):
        tag = f"[{q.get('id', '#' + str(n))}]"
        qid = q.get("id")
        qtype = q.get("type", "qcm")
        if not qid:
            errors.append(f"Question n°{n} sans id.")
        elif qid in ids:
            errors.append(f"{tag} id en double.")
        ids[qid] = True
        if qtype not in TYPES:
            errors.append(f"{tag} type inconnu {qtype!r} (types : {', '.join(TYPES)}).")
        if q.get("cat") not in cats:
            errors.append(f"{tag} categorie inconnue : {q.get('cat')!r}.")
        if q.get("level", 2) not in LEVELS:
            errors.append(f"{tag} level doit valoir 1, 2 ou 3.")
        if not (q.get("q") or "").strip():
            errors.append(f"{tag} enonce vide.")
        why = (q.get("why") or "").strip()
        if len(why) < 30:
            errors.append(f"{tag} explication absente ou trop courte (30 caracteres minimum).")

        # ---- contenu propre a chaque type
        code = q.get("code")
        rebuilt = None  # code reconstitue (pour les trous)
        if qtype == "qcm":
            opts = q.get("options") or []
            if not 3 <= len(opts) <= 5:
                errors.append(f"{tag} une question a choix multiple doit avoir 3 a 5 options ({len(opts)} trouvees).")
            check_options(tag, opts, errors, warnings, allow=q.get("allow", ()))
        elif qtype == "vf":
            if not isinstance(q.get("truth"), bool):
                errors.append(f"{tag} une question vrai/faux doit avoir \"truth\": true ou false.")
            if not q.get("show"):
                errors.append(f"{tag} une question vrai/faux doit montrer le code concerne : ajoute \"show\": [\"fichier:debut-fin\"].")
        elif qtype == "trou":
            blanks = q.get("blanks") or []
            markers = [int(x) for x in BLANK.findall(code or "")]
            if not code or not markers:
                errors.append(f"{tag} un code a trous doit avoir un \"code\" avec des marqueurs ___1___, ___2___...")
            elif markers != list(range(1, len(markers) + 1)):
                errors.append(f"{tag} les marqueurs doivent etre ___1___, ___2___... dans l'ordre (trouve {markers}).")
            if not 1 <= len(blanks) <= 4 or len(blanks) != len(markers):
                errors.append(f"{tag} il faut 1 a 4 blancs, avec autant de \"blanks\" que de marqueurs.")
            for k, b in enumerate(blanks, 1):
                bo = b.get("options") or []
                if not 2 <= len(bo) <= 5:
                    errors.append(f"{tag} blanc n°{k} : 2 a 5 options (la bonne en premier).")
                check_options(tag, bo, errors, warnings, what=f"options du blanc {k}")
            if code and blanks and len(blanks) == len(markers):
                rebuilt = BLANK.sub(lambda m: str(blanks[int(m.group(1)) - 1]["options"][0]), code)
        elif qtype == "saisie":
            ans = q.get("answers") or []
            if not ans or any(not str(a).strip() for a in ans):
                errors.append(f"{tag} une question a saisir doit avoir \"answers\": [reponses acceptees].")
        elif qtype == "ordre":
            items = q.get("items") or []
            if not 3 <= len(items) <= 7:
                errors.append(f"{tag} une question \"ordre\" doit avoir 3 a 7 etapes dans le bon ordre.")
            check_options(tag, items, errors, warnings, what="etapes")

        if re.search(r"\bligne\s+\d+\b", q.get("q", "") + why, re.I):
            warnings.append(f"{tag} cite un numero de ligne : fragile, le code bouge. Cite le nom de la fonction.")

        # ---- source
        src = q.get("src")
        if not src and not q.get("general"):
            errors.append(f"{tag} pas de \"src\" (fichier:ligne qui prouve la reponse). Mets \"general\": true seulement pour une question de culture generale.")
        src_path = None
        src_rev = None
        if src:
            sp, st, en, src_rev = parse_ref(src)
            text_src = get_text(sp, src_rev) if src_rev else (get_text(sp) if sp in files else None)
            if text_src is None:
                errors.append(f"{tag} src={src!r} : fichier inconnu" + (f" a la version {src_rev}." if src_rev else " du projet."))
            else:
                src_path = sp
                total = text_src.count("\n") + 1
                if st and max(st, en or st) > total:
                    errors.append(f"{tag} src={src!r} : le fichier n'a que {total} lignes.")
            if scoped and not src_rev and sp not in scope_files:
                outside.append(qid)

        # ---- le code cite (ou reconstitue) doit exister vraiment
        for label, snippet in (("le code cite", code if qtype != "trou" else None), ("le code reconstitue", rebuilt)):
            if not snippet:
                continue
            in_pref, anywhere = exists_in_project(snippet, src_path, src_rev)
            if not anywhere:
                errors.append(f"{tag} {label} n'existe dans aucun fichier du projet : recopie-le exactement.")
            elif src_path and not in_pref:
                errors.append(f"{tag} {label} n'est pas dans {src_path} (mais existe ailleurs : corrige src).")

        # ---- extraits affiches apres la reponse
        for ref in q.get("show") or []:
            sp, st, en, rev = parse_ref(ref)
            text_show = get_text(sp, rev) if rev else (get_text(sp) if sp in files else None)
            if text_show is None:
                errors.append(f"{tag} show={ref!r} : fichier inconnu" + (f" a la version {rev}." if rev else " du projet."))
                continue
            total = text_show.count("\n") + 1
            if st is None:
                errors.append(f"{tag} show={ref!r} : indique les lignes (fichier:debut-fin).")
            elif en < st or en > total:
                errors.append(f"{tag} show={ref!r} : intervalle de lignes invalide (le fichier a {total} lignes).")
            elif en - st + 1 > MAX_SHOW_LINES:
                errors.append(f"{tag} show={ref!r} : plus de {MAX_SHOW_LINES} lignes, montre seulement l'essentiel.")
        if not q.get("show") and not q.get("general") and qtype != "vf":
            warnings.append(f"{tag} pas de \"show\" : montre le code ou la chose est definie ET utilisee, c'est la qu'on apprend.")

        for c in q.get("covers", []) or []:
            if c not in known and c not in {e.get("id") for e in quiz.get("exclude", [])}:
                errors.append(f"{tag} covers={c!r} : identifiant absent de l'inventaire.")
        if q.get("verify"):
            v = q["verify"]
            if not isinstance(v, dict) or not v.get("cmd") or "expect" not in v:
                errors.append(f"{tag} verify doit etre {{\"cmd\": ..., \"expect\": ...}}.")
            else:
                verify_jobs.append((tag, v))
        elif qtype == "saisie" or q.get("tag") == "enigme":
            warnings.append(f"{tag} enigme / saisie sans \"verify\" : lance le vrai code pour calculer la reponse, ne la devine pas.")

    if run_verify:
        for tag, v in verify_jobs:
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            # {{SCRIPTS}} = dossier des outils du plugin, {{ROOT}} = dossier du projet
            cmd = v["cmd"].replace("{{SCRIPTS}}", os.path.dirname(os.path.abspath(__file__))).replace("{{ROOT}}", os.path.abspath(root))
            try:
                res = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True,
                                     timeout=int(v.get("timeout", 60)), env=env)
            except subprocess.TimeoutExpired:
                errors.append(f"{tag} verify : la commande depasse le delai.")
                continue
            got = res.stdout.strip()
            if res.returncode != 0:
                errors.append(f"{tag} verify : la commande echoue ({res.returncode}) : {res.stderr.strip()[:120]}")
            elif got != str(v["expect"]).strip():
                errors.append(f"{tag} verify : le code donne {got!r} mais le quiz attend {str(v['expect']).strip()!r}.")
    elif verify_jobs:
        warnings.append(f"{len(verify_jobs)} question(s) ont un \"verify\" non execute : relance avec --run-verify.")

    if scoped and outside and len(outside) / max(len(qs), 1) > 0.25:
        warnings.append(f"{len(outside)} question(s) sur {len(qs)} portent sur des fichiers hors perimetre "
                        f"({', '.join(outside[:5])}{'...' if len(outside) > 5 else ''}). Un quiz cible reste sur ce qui a change, "
                        "sauf quelques questions de contexte (ce qui appelle le code modifie, ce qui l'utilise).")

    # doublons de questions
    for i in range(len(qs)):
        for j in range(i + 1, len(qs)):
            a = (qs[i].get("q", "") + (qs[i].get("code") or ""))
            b = (qs[j].get("q", "") + (qs[j].get("code") or ""))
            if len(a) > 25 and difflib.SequenceMatcher(None, a, b).ratio() > 0.88:
                warnings.append(f"[{qs[i].get('id')}] et [{qs[j].get('id')}] se ressemblent beaucoup : fusionne ou reformule.")

    # biais de longueur (qcm a 4 choix) : le RANG de la bonne reponse (par longueur) doit etre reparti
    # a peu pres egalement. Rallonger d'un mot la mauvaise reponse la plus proche ne suffit pas :
    # cela place la bonne reponse en 2e position et reste un indice.
    mcq = [q for q in qs if q.get("type", "qcm") == "qcm" and len(q.get("options") or []) >= 3]
    if len(mcq) >= 12:
        rank_count = {}
        ratios = []
        for q in mcq:
            lens = [len(str(o)) for o in q["options"]]
            rank = 1 + sum(1 for x in lens[1:] if x > lens[0])      # 1 = la plus longue
            rank_count[rank] = rank_count.get(rank, 0) + 1
            ratios.append(lens[0] / (sum(lens[1:]) / len(lens[1:])))
        n_mcq = len(mcq)
        longest = rank_count.get(1, 0) / n_mcq
        top_half = sum(v for r, v in rank_count.items() if r <= len(mcq[0]["options"]) // 2) / n_mcq
        mean_ratio = sum(ratios) / len(ratios)
        shortest = rank_count.get(max(rank_count), 0) / n_mcq
        if longest > 0.35:
            warnings.append(f"La bonne reponse est la plus longue dans {round(100 * longest)} % des QCM (hasard : 25 %) : on la devine sans comprendre.")
        if top_half > 0.62:
            warnings.append(f"La bonne reponse est parmi les plus longues dans {round(100 * top_half)} % des QCM (hasard : 50 %) : "
                            "rallonger la mauvaise reponse la plus proche ne suffit pas, il faut des bonnes reponses courtes et des mauvaises detaillees.")
        if mean_ratio > 1.08 or mean_ratio < 0.92:
            warnings.append(f"La bonne reponse est en moyenne {round(100 * (mean_ratio - 1))} % plus longue que les mauvaises (vise entre -8 % et +8 %).")
        if shortest < 0.15:
            warnings.append(f"La bonne reponse n'est la plus courte que dans {round(100 * shortest)} % des QCM (hasard : 25 %) : "
                            "ecris de temps en temps une bonne reponse breve et des mauvaises plus detaillees.")
    # equilibre
    levels = {1: 0, 2: 0, 3: 0}
    for q in qs:
        levels[q.get("level", 2)] = levels.get(q.get("level", 2), 0) + 1
    n = max(len(qs), 1)
    if levels[1] / n > 0.5 or levels[3] / n < 0.08 or levels[2] / n < 0.25:
        warnings.append(f"Niveaux desequilibres : bases {levels[1]}, comprendre {levels[2]}, oral {levels[3]}. Vise environ 30 % / 45 % / 25 %.")
    codeq = sum(1 for q in qs if q.get("code"))
    if codeq / n < 0.2:
        warnings.append(f"Seulement {codeq} question(s) sur du vrai code ({round(100 * codeq / n)} %). Vise au moins 20 %.")
    vf = sum(1 for q in qs if q.get("type") == "vf")
    if vf / n > 0.12:
        warnings.append(f"{vf} questions vrai/faux ({round(100 * vf / n)} %) : on les devine une fois sur deux, limite-les a 12 %.")
    active = sum(1 for q in qs if q.get("type") in ACTIVE_TYPES or q.get("tag") == "enigme")
    if active / n < 0.25:
        warnings.append(f"Seulement {active} exercice(s) pratique(s) (code a trous, saisie, ordre, enigme) : {round(100 * active / n)} %. "
                        "Vise au moins 25 % : on retient ce qu'on manipule, pas ce qu'on reconnait.")
    for c in quiz.get("categories", []):
        k = sum(1 for q in qs if q.get("cat") == c["id"])
        if k < (2 if scoped else 4):
            warnings.append(f"Categorie « {c['name']} » : seulement {k} question(s).")
    return levels, codeq, vf, active


def coverage(quiz, inventory, explicit_only):
    """Calcule les elements requis couverts / non couverts."""
    excluded = {e.get("id"): e.get("reason", "") for e in quiz.get("exclude", [])}
    required = [i for i in inventory["items"] if i["required"] and i["id"] not in excluded]
    # les elements ajoutes a la main
    for extra in quiz.get("extra_items", []) or []:
        required.append({"id": extra["id"], "kind": "extra", "path": "", "name": extra.get("name", extra["id"]),
                         "line": 0, "weight": 1, "required": True})
    qs = quiz.get("questions", [])
    counts = {i["id"]: {"explicit": 0, "auto": 0, "qs": []} for i in required}
    for q in qs:
        text = q_text(q)
        text_routes = norm_route(text)
        explicit = set(q.get("covers") or [])
        for it in required:
            hit = counts[it["id"]]
            if it["id"] in explicit:
                hit["explicit"] += 1
                hit["qs"].append(q.get("id"))
            elif not explicit_only and mentions(it, text, text_routes):
                hit["auto"] += 1
                hit["qs"].append(q.get("id"))
    return required, counts, excluded


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quiz", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--inventory", help="inventaire deja calcule (sinon recalcule)")
    ap.add_argument("--explicit-only", action="store_true", help="ne compte que les champs \"covers\"")
    ap.add_argument("--min-symbols", type=float, default=0.9, help="part minimale de classes/fonctions couvertes (defaut 0.9)")
    ap.add_argument("--min-files", type=float, default=1.0, help="part minimale de fichiers couverts (defaut 1)")
    ap.add_argument("--min-tests", type=float, default=1.0, help="part minimale de fichiers de test couverts (defaut 1)")
    ap.add_argument("--min-others", type=float, default=1.0, help="routes, cibles de build, elements ajoutes (defaut 1)")
    ap.add_argument("--run-verify", action="store_true",
                    help="execute les commandes \"verify\" des questions (elles lancent le vrai code du projet)")
    ap.add_argument("--changed-since", help="perimetre : ce qui a change depuis cette reference git (sinon : champ scope de quiz.json)")
    ap.add_argument("--paths", nargs="+", help="perimetre : ces fichiers ou dossiers (sinon : champ scope de quiz.json)")
    ap.add_argument("--json", action="store_true", help="sortie JSON")
    args = ap.parse_args()

    quiz = load_json(args.quiz)
    qscope = quiz.get("scope") or {}
    changed_since = args.changed_since or qscope.get("changed_since")
    paths = args.paths or qscope.get("paths")
    inventory = load_json(args.inventory) if args.inventory else inv_mod.build(args.root, changed_since, paths)
    errors, warnings = [], []
    levels, codeq, vf, active = check_questions(quiz, inventory, args.root, errors, warnings, args.run_verify)
    required, counts, excluded = coverage(quiz, inventory, args.explicit_only)

    groups = {"file": ("Fichiers source", args.min_files), "test_file": ("Fichiers de test", args.min_tests),
              "class": ("Classes", args.min_symbols), "function": ("Fonctions", args.min_symbols),
              "method": ("Methodes", args.min_symbols), "route": ("Routes", args.min_others),
              "target": ("Cibles de build", args.min_others), "extra": ("Elements ajoutes", args.min_others)}
    rows, failed = [], []
    for kind, (label, minimum) in groups.items():
        its = [i for i in required if i["kind"] == kind]
        if not its:
            continue
        covered = [i for i in its if counts[i["id"]]["explicit"] + counts[i["id"]]["auto"] > 0]
        ratio = len(covered) / len(its)
        rows.append((label, len(covered), len(its), ratio, minimum))
        if ratio + 1e-9 < minimum:
            failed.append(label)
    n_q = len(quiz.get("questions", []))
    if len(required) >= 8 and n_q > 30 and n_q > 2.2 * len(required):
        warnings.append(f"{n_q} questions pour {len(required)} elements a couvrir ({round(n_q / len(required), 1)} par element) : c'est trop. "
                        "On n'apprend pas 200 questions. Garde l'essentiel (vise 1 a 2 par element), les exercices et les questions de 'pourquoi', "
                        "et retire le vocabulaire, les doublons et les micro-questions sur une ligne deja vue dans un code a trous.")
    missing = [i for i in required if counts[i["id"]]["explicit"] + counts[i["id"]]["auto"] == 0]
    thin = [i for i in required if i["weight"] >= 15 and i["kind"] in ("file", "function", "method", "class")
            and counts[i["id"]]["explicit"] + counts[i["id"]]["auto"] == 1]

    if args.json:
        print(json.dumps({"errors": errors, "warnings": warnings, "coverage": [
            {"label": r[0], "covered": r[1], "total": r[2]} for r in rows],
            "missing": [i["id"] for i in missing], "thin": [i["id"] for i in thin]}, ensure_ascii=False, indent=1))
    else:
        n = len(quiz.get("questions", []))
        if inventory.get("scope"):
            sc = inventory["scope"]
            print("PERIMETRE : " + (f"modifie depuis {sc['changed_since']} " if sc["changed_since"] else "")
                  + (f"dans {', '.join(sc['paths'])} " if sc["paths"] else "") + f"({len(sc['files'])} fichier(s))")
        print(f"QUIZ : {n} questions | niveaux 1/2/3 = {levels[1]}/{levels[2]}/{levels[3]} | sur du code : {codeq} | exercices pratiques : {active} | vrai/faux : {vf}")
        print()
        print("ERREURS (a corriger obligatoirement)" if errors else "ERREURS : aucune")
        for e in errors:
            print("  x", e)
        print()
        print("AVERTISSEMENTS (a lire, souvent a corriger)" if warnings else "AVERTISSEMENTS : aucun")
        for w in warnings:
            print("  !", w)
        print()
        print("COUVERTURE DU PROJET" + (" (champs covers uniquement)" if args.explicit_only else ""))
        for label, c, t, ratio, minimum in rows:
            flag = "ok " if ratio + 1e-9 >= minimum else "BAS"
            print(f"  {flag} {label:18s} {c:3d} / {t:3d}  ({round(100 * ratio):3d} %, minimum {round(100 * minimum)} %)")
        if excluded:
            print(f"  ({len(excluded)} element(s) exclu(s) volontairement : " + ", ".join(sorted(excluded)) + ")")
        if missing:
            print()
            print(f"NON COUVERTS ({len(missing)})")
            by_path = {}
            for i in missing:
                by_path.setdefault(i["path"] or "(ajouts)", []).append(i)
            for path, lst in sorted(by_path.items()):
                print(f"  {path}")
                for i in lst:
                    print(f"     - {i['kind']:9s} {i['name']}   id: {i['id']}")
        if thin:
            print()
            print("COUVERTS PAR UNE SEULE QUESTION alors qu'ils sont importants (ajoute-en une 2e, d'un autre type)")
            for i in thin:
                print(f"  - {i['id']}")
    if errors:
        sys.exit(1)
    if failed:
        if not args.json:
            print("\nCouverture insuffisante pour : " + ", ".join(failed))
        sys.exit(2)


if __name__ == "__main__":
    main()
