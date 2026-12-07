#!/usr/bin/env python3
"""Inventaire d'un projet : fichiers, fonctions, classes, tests, routes, cibles de build.

Sert de liste de controle pour le quiz : chaque element "requis" doit etre couvert
par au moins une question (voir check_quiz.py).

Usage :
    python inventory.py --root /chemin/du/projet [--out inventory.json] [--summary]

Quiz cible (une fonctionnalite, une branche) :
    --changed-since REF   ne garde comme "requis" que ce qui a change depuis REF (ex : main).
                          Compare l'arbre de travail au point de depart de la branche (merge-base),
                          fichiers non suivis compris.
    --paths A B ...       ne garde que ces fichiers ou dossiers (relatifs a --root).
    Les deux options se combinent (intersection). Les elements hors perimetre restent dans
    l'inventaire (on peut les citer) mais ne sont plus "requis".

Aucune dependance : bibliotheque standard uniquement (Python 3.8+).
"""

import argparse
import ast
import json
import os
import re
import subprocess
import sys

SKIP_DIRS = {
    ".git", "node_modules", "venv", ".venv", "env", "__pycache__", "dist", "build",
    "target", ".idea", ".vscode", "coverage", "htmlcov", ".pytest_cache", ".ruff_cache",
    ".mypy_cache", ".next", ".gradle", "vendor", ".tox", "site-packages", "docs_build",
}
SKIP_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Pipfile.lock",
    "Cargo.lock", "composer.lock", "go.sum", "gradle.lockfile",
}
BINARY_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".pdf", ".zip", ".gz", ".tar", ".jar",
    ".class", ".pyc", ".so", ".dll", ".exe", ".woff", ".woff2", ".ttf", ".mp3", ".mp4",
    ".webp", ".bin", ".db", ".sqlite", ".iml",
}
MAX_BYTES = 400_000

LANG_BY_EXT = {
    ".py": "python", ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js", ".ts": "js",
    ".tsx": "js", ".java": "java", ".kt": "kotlin", ".cs": "java", ".scala": "java",
    ".go": "go", ".rs": "rust", ".c": "c", ".h": "c", ".cpp": "c", ".cc": "c", ".hpp": "c",
    ".php": "php", ".rb": "ruby", ".sh": "shell", ".swift": "swift",
}
CONFIG_EXT = {".yml", ".yaml", ".toml", ".json", ".ini", ".cfg", ".env", ".properties", ".xml", ".gradle"}
DOC_EXT = {".md", ".rst", ".txt", ".adoc"}

TEST_PATH = re.compile(
    r"(^|/)(tests?|__tests__|spec|specs)(/|$)|(^|/)test_[^/]*$|_test\.[a-z]+$|\.test\.[a-z]+$|"
    r"\.spec\.[a-z]+$|Tests?\.(java|kt|cs|scala)$|(^|/)conftest\.py$"
)


def list_files(root):
    """Liste les fichiers du projet (git ls-files si possible, sinon parcours)."""
    paths = []
    if os.path.isdir(os.path.join(root, ".git")):
        try:
            out = subprocess.run(
                ["git", "-C", root, "ls-files"], capture_output=True, text=True, check=True
            ).stdout
            paths = [p for p in out.split("\n") if p]
        except (OSError, subprocess.CalledProcessError):
            paths = []
    if not paths:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for name in filenames:
                paths.append(os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/"))
    keep = []
    for p in paths:
        parts = p.split("/")
        if any(part in SKIP_DIRS for part in parts[:-1]) or parts[-1] in SKIP_FILES:
            continue
        ext = os.path.splitext(p)[1].lower()
        if ext in BINARY_EXT:
            continue
        full = os.path.join(root, p)
        if not os.path.isfile(full) or os.path.getsize(full) > MAX_BYTES:
            continue
        keep.append(p)
    return sorted(keep)


def read(root, path):
    """Lit un fichier texte, renvoie None s'il n'est pas lisible."""
    try:
        with open(os.path.join(root, path), encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def classify(path):
    """Renvoie test / source / config / doc / build / other."""
    base = os.path.basename(path)
    ext = os.path.splitext(path)[1].lower()
    if TEST_PATH.search(path):
        return "test"
    if base in ("Makefile", "makefile", "GNUmakefile", "Dockerfile", "Jenkinsfile") or base.startswith("Dockerfile"):
        return "build"
    if ext in LANG_BY_EXT:
        return "source"
    if ext in DOC_EXT:
        return "doc"
    if ext in CONFIG_EXT or base.startswith(".") and ext == "":
        return "config"
    return "other"


# ---------------------------------------------------------------- Python (ast)
def python_symbols(text):
    """Fonctions, classes et methodes d'un fichier Python."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    syms = []

    def visit(node, prefix, in_function=False):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                is_class = isinstance(child, ast.ClassDef)
                qual = prefix + child.name
                doc = (ast.get_docstring(child) or "").split("\n")[0]
                decorators = []
                for d in child.decorator_list:
                    target = d.func if isinstance(d, ast.Call) else d
                    decorators.append(ast.unparse(target) if hasattr(ast, "unparse") else "")
                raises = sum(isinstance(n, ast.Raise) for n in ast.walk(child))
                kind = "class" if is_class else ("method" if prefix else "function")
                if in_function:
                    kind = "inner"  # fonction definie dans une autre fonction : un detail
                syms.append({
                    "name": qual, "kind": kind, "line": child.lineno,
                    "end": getattr(child, "end_lineno", child.lineno), "doc": doc,
                    "decorators": decorators, "raises": raises,
                })
                visit(child, qual + ".", in_function or not is_class)
            elif isinstance(child, ast.Assign) and not prefix:
                for t in child.targets:
                    if isinstance(t, ast.Name) and t.id.isupper() and len(t.id) > 2:
                        syms.append({"name": t.id, "kind": "constant", "line": child.lineno,
                                     "end": child.lineno, "doc": "", "decorators": [], "raises": 0})

    visit(tree, "")
    return syms


# ---------------------------------------------------------------- autres langages (regex)
REGEXES = {
    "js": [
        ("function", r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*(\w+)"),
        ("class", r"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+(\w+)"),
        ("function", r"^\s*(?:export\s+)?const\s+(\w+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>"),
    ],
    "java": [
        ("class", r"^\s*(?:public|protected|private|abstract|final|static|sealed|partial|\s)*\s*(?:class|interface|enum|record)\s+(\w+)"),
        ("method", r"^\s*(?:public|protected|private|static|final|abstract|synchronized|override|async|virtual|\s)+[\w<>\[\],.?\s]+?\s+(\w+)\s*\([^;{]*\)\s*(?:throws\s+[\w\s,.]+)?\s*\{"),
    ],
    "kotlin": [
        ("class", r"^\s*(?:data\s+|sealed\s+|open\s+|abstract\s+|enum\s+)*(?:class|interface|object)\s+(\w+)"),
        ("function", r"^\s*(?:private\s+|public\s+|internal\s+|override\s+|suspend\s+|inline\s+)*fun\s+(?:<[^>]*>\s*)?(?:[\w.]+\.)?(\w+)\s*\("),
    ],
    "go": [
        ("function", r"^func\s+(?:\([^)]*\)\s*)?(\w+)\s*\("),
        ("class", r"^type\s+(\w+)\s+(?:struct|interface)"),
    ],
    "rust": [
        ("function", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+(\w+)"),
        ("class", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait)\s+(\w+)"),
    ],
    "c": [
        ("class", r"^\s*(?:typedef\s+)?(?:class|struct)\s+(\w+)"),
        ("function", r"^[A-Za-z_][\w:<>\*&\s]*?\s+\**(\w+)\s*\([^;{)]*\)\s*(?:const)?\s*\{"),
    ],
    "php": [
        ("function", r"^\s*(?:public|protected|private|static|abstract|final|\s)*function\s+(\w+)"),
        ("class", r"^\s*(?:abstract\s+|final\s+)?(?:class|interface|trait)\s+(\w+)"),
    ],
    "ruby": [
        ("function", r"^\s*def\s+(?:self\.)?(\w+[?!]?)"),
        ("class", r"^\s*(?:class|module)\s+(\w+)"),
    ],
    "shell": [
        ("function", r"^\s*(?:function\s+)?(\w+)\s*\(\)\s*\{"),
    ],
    "swift": [
        ("function", r"^\s*(?:public|private|internal|open|static|final|override|\s)*func\s+(\w+)"),
        ("class", r"^\s*(?:public|private|internal|open|final|\s)*(?:class|struct|enum|protocol)\s+(\w+)"),
    ],
}
NOT_NAMES = {"if", "for", "while", "switch", "catch", "return", "else", "new", "sizeof", "do"}


def regex_symbols(lang, text):
    """Symboles d'un fichier non Python, par expressions regulieres (approximatif)."""
    syms = []
    seen = set()
    lines = text.split("\n")
    for kind, rx in REGEXES.get(lang, []):
        pattern = re.compile(rx)
        for i, line in enumerate(lines, 1):
            m = pattern.match(line)
            if not m:
                continue
            name = m.group(1)
            if name in NOT_NAMES or (name, i) in seen:
                continue
            seen.add((name, i))
            # la taille est inconnue hors Python : on ne les considere jamais comme triviales
            syms.append({"name": name, "kind": kind, "line": i, "end": None, "doc": "",
                         "decorators": [], "raises": 0})
    return sorted(syms, key=lambda s: s["line"])


# ---------------------------------------------------------------- tests
def test_functions(lang, text):
    """Noms des tests d'un fichier de test."""
    out = []
    lines = text.split("\n")
    if lang == "python":
        for i, line in enumerate(lines, 1):
            m = re.match(r"\s*(?:async\s+)?def\s+(test\w*)\s*\(", line)
            if m:
                out.append((m.group(1), i))
    elif lang == "js":
        for i, line in enumerate(lines, 1):
            m = re.match(r"\s*(?:it|test)(?:\.\w+)?\s*\(\s*[`'\"](.+?)[`'\"]", line)
            if m:
                out.append((m.group(1), i))
    elif lang in ("java", "kotlin"):
        for i, line in enumerate(lines, 1):
            if re.match(r"\s*@Test\b", line):
                for j in range(i, min(i + 5, len(lines))):
                    m = re.search(r"(?:void|fun)\s+(\w+)\s*\(", lines[j])
                    if m:
                        out.append((m.group(1), j + 1))
                        break
    elif lang == "go":
        for i, line in enumerate(lines, 1):
            m = re.match(r"func\s+(Test\w+)\s*\(", line)
            if m:
                out.append((m.group(1), i))
    elif lang == "rust":
        for i, line in enumerate(lines, 1):
            if re.match(r"\s*#\[test\]", line) and i < len(lines):
                m = re.search(r"fn\s+(\w+)", lines[i])
                if m:
                    out.append((m.group(1), i + 1))
    return out


# ---------------------------------------------------------------- build / config
def make_targets(text):
    """Cibles d'un Makefile (hors cibles techniques)."""
    out = []
    lines = text.split("\n")
    for i, line in enumerate(lines, 1):
        m = re.match(r"^([A-Za-z0-9][\w.\-]*)\s*:(?![=])", line)
        if m and "%" not in m.group(1):
            recipe = []
            for nxt in lines[i:]:
                if nxt.startswith("\t"):
                    recipe.append(nxt.strip())
                elif nxt.strip() == "":
                    continue
                else:
                    break
            out.append({"name": m.group(1), "line": i, "recipe": recipe})
    return out


def package_scripts(text):
    """Scripts d'un package.json."""
    try:
        data = json.loads(text)
    except ValueError:
        return []
    return [{"name": k, "recipe": [v]} for k, v in (data.get("scripts") or {}).items()]


def openapi_routes(text):
    """Routes decrites dans un fichier OpenAPI (analyse simple, par indentation)."""
    if not re.search(r"^openapi\s*:", text, re.M):
        return []
    routes = []
    lines = text.split("\n")
    in_paths = False
    path = method = None
    for line in lines:
        if re.match(r"^paths\s*:", line):
            in_paths = True
            continue
        if in_paths and re.match(r"^\S", line) and not line.startswith("#"):
            in_paths = False
        if not in_paths:
            continue
        m = re.match(r"^  (/\S*)\s*:\s*$", line)
        if m:
            path, method = m.group(1), None
            continue
        m = re.match(r"^    (get|post|put|delete|patch|head|options)\s*:\s*$", line)
        if m and path:
            method = m.group(1).upper()
            routes.append({"method": method, "path": path, "codes": []})
            continue
        m = re.match(r"^        ['\"]?(\d{3}|default)['\"]?\s*:", line)
        if m and routes and method:
            routes[-1]["codes"].append(m.group(1))
    return routes


def doc_headings(text):
    """Titres d'un fichier Markdown."""
    return [(m.group(2).strip(), i) for i, line in enumerate(text.split("\n"), 1)
            for m in [re.match(r"^(#{1,3})\s+(.+)$", line)] if m]


# ---------------------------------------------------------------- git et perimetre
def git(root, *args):
    """Lance git dans le dossier du projet, renvoie (code, sortie)."""
    try:
        res = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True)
    except OSError:
        return 127, ""
    return res.returncode, res.stdout


def read_at(root, path, ref):
    """Contenu d'un fichier a une version git (ref), ou None s'il n'existe pas a cette version."""
    code, out = git(root, "show", f"{ref}:./{path}")
    return out if code == 0 else None


def merge_base(root, ref):
    """Point de depart de la branche courante par rapport a ref (ou ref lui-meme)."""
    code, out = git(root, "merge-base", ref, "HEAD")
    return out.strip() if code == 0 and out.strip() else ref


def changed_lines(root, ref):
    """{chemin: [(debut, fin), ...]} des lignes modifiees ou ajoutees depuis ref (cote nouveau)."""
    base = merge_base(root, ref)
    code, out = git(root, "diff", "--relative", "-U0", "--no-color", "--diff-filter=AMR", base)
    if code != 0:
        sys.exit(f"git diff impossible depuis {ref!r} : la reference existe-t-elle ? (git -C {root} diff {base})")
    result, current = {}, None
    for line in out.split("\n"):
        if line.startswith("+++ "):
            current = line[4:].strip()
            current = current[2:] if current.startswith("b/") else None if current == "/dev/null" else current
            if current:
                result.setdefault(current, [])
        elif line.startswith("@@") and current:
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", line)
            if m:
                start = int(m.group(1))
                count = int(m.group(2)) if m.group(2) is not None else 1
                result[current].append((start, start + max(count, 1) - 1))
    # fichiers neufs non suivis par git : entierement modifies
    code, out = git(root, "ls-files", "--others", "--exclude-standard")
    for path in out.split("\n"):
        if path and path not in result:
            text = read(root, path)
            if text is not None:
                result[path] = [(1, text.count("\n") + 1)]
    return result


def in_paths(path, paths):
    """Vrai si path est l'un des chemins donnes ou se trouve dans l'un des dossiers donnes."""
    for p in paths:
        p = p.rstrip("/")
        if path == p or path.startswith(p + "/"):
            return True
    return False


def build_scope(root, changed_since=None, paths=None):
    """Decrit le perimetre : {chemin: lignes modifiees ou None} (None = tout le fichier), ou None si pas de perimetre."""
    if not changed_since and not paths:
        return None
    scope = {}
    if changed_since:
        for path, ranges in changed_lines(root, changed_since).items():
            scope[path] = ranges
    if paths:
        if changed_since:
            scope = {p: r for p, r in scope.items() if in_paths(p, paths)}
        else:
            for path in list_files(root):
                if in_paths(path, paths):
                    scope[path] = None
    return scope


def overlaps(ranges, start, end):
    """Vrai si [start, end] touche une des lignes modifiees (ranges=None : tout le fichier est dans le perimetre)."""
    if ranges is None:
        return True
    return any(a <= end and start <= b for a, b in ranges)


# ---------------------------------------------------------------- inventaire
def build(root, changed_since=None, paths=None):
    """Construit l'inventaire complet."""
    scope = build_scope(root, changed_since, paths)
    files, items = [], []
    for path in list_files(root):
        text = read(root, path)
        if text is None:
            continue
        kind = classify(path)
        ext = os.path.splitext(path)[1].lower()
        lang = LANG_BY_EXT.get(ext)
        n_lines = text.count("\n") + 1
        entry = {"path": path, "kind": kind, "lang": lang, "lines": n_lines, "symbols": []}

        if kind in ("source", "test") and lang:
            syms = python_symbols(text) if lang == "python" else regex_symbols(lang, text)
            entry["symbols"] = syms
        if kind == "test" and lang:
            entry["tests"] = [{"name": n, "line": ln} for n, ln in test_functions(lang, text)]
        if kind == "build" and os.path.basename(path).lower().endswith("makefile"):
            entry["targets"] = make_targets(text)
        if os.path.basename(path) == "package.json":
            entry["targets"] = package_scripts(text)
        if ext in (".yml", ".yaml"):
            routes = openapi_routes(text)
            if routes:
                entry["routes"] = routes
        if kind == "doc" and ext in (".md", ".rst"):
            entry["headings"] = [{"title": t, "line": ln} for t, ln in doc_headings(text)]
        files.append(entry)
        # hors Python, la fin d'un symbole est inconnue : on prend la ligne avant le symbole suivant
        syms = entry["symbols"]
        for i, sym in enumerate(syms):
            if sym["end"] is None:
                sym["span_end"] = (syms[i + 1]["line"] - 1) if i + 1 < len(syms) else n_lines
            else:
                sym["span_end"] = sym["end"]

    for f in files:
        path, kind = f["path"], f["kind"]
        if kind == "source":
            # un __init__.py sans aucun symbole est un simple marqueur de package
            marker = os.path.basename(path) == "__init__.py" and not f["symbols"]
            items.append({"id": path, "kind": "file", "path": path, "name": os.path.basename(path),
                          "line": 1, "required": not marker, "weight": f["lines"]})
            for s in f["symbols"]:
                short = s["name"].split(".")[-1]
                dunder = short.startswith("__") and short.endswith("__")
                private = short.startswith("_") and not dunder
                size = (s["end"] - s["line"] + 1) if s["end"] else 3
                trivial = s["kind"] in ("constant",) or (s["kind"] != "class" and size <= 2 and not s["raises"])
                required = (not private) and (not dunder) and (not trivial) and s["kind"] not in ("constant", "inner")
                items.append({"id": f"{path}::{s['name']}", "kind": s["kind"], "path": path,
                              "name": s["name"], "line": s["line"], "required": required,
                              "weight": size, "doc": s["doc"]})
        elif kind == "test":
            items.append({"id": path, "kind": "test_file", "path": path, "name": os.path.basename(path),
                          "line": 1, "required": True, "weight": f["lines"]})
            for t in f.get("tests", []):
                items.append({"id": f"{path}::{t['name']}", "kind": "test", "path": path,
                              "name": t["name"], "line": t["line"], "required": False, "weight": 1})
        elif kind == "build":
            for t in f.get("targets", []):
                items.append({"id": f"make:{t['name']}", "kind": "target", "path": path,
                              "name": t["name"], "line": t.get("line", 1), "required": True, "weight": 1})
        elif kind == "config":
            for t in f.get("targets", []):
                items.append({"id": f"script:{t['name']}", "kind": "target", "path": path,
                              "name": t["name"], "line": 1, "required": True, "weight": 1})
            for r in f.get("routes", []):
                items.append({"id": f"route:{r['method']} {r['path']}", "kind": "route", "path": path,
                              "name": f"{r['method']} {r['path']}", "line": 1, "required": True, "weight": 1,
                              "codes": r["codes"]})
            items.append({"id": path, "kind": "config", "path": path, "name": os.path.basename(path),
                          "line": 1, "required": False, "weight": f["lines"]})
        elif kind == "doc":
            for h in f.get("headings", []):
                items.append({"id": f"{path}#{h['title']}", "kind": "doc", "path": path,
                              "name": h["title"], "line": h["line"], "required": False, "weight": 1})
    if scope is not None:
        spans = {(f["path"], sy["name"]): (sy["line"], sy["span_end"]) for f in files for sy in f["symbols"]}
        for it in items:
            if it["path"] not in scope:
                inside = False
            elif it["kind"] in ("class", "function", "method", "inner", "constant", "test"):
                a, b = spans.get((it["path"], it["name"]), (it["line"], it["line"]))
                inside = overlaps(scope[it["path"]], a, b)
            else:
                inside = True
            it["in_scope"] = inside
            if not inside:
                it["required"] = False
        # un fichier de test change est a couvrir ; une cible de build l'est seulement si son fichier a change
    return {"root": os.path.abspath(root), "files": files, "items": items,
            "scope": None if scope is None else {"changed_since": changed_since, "paths": paths or [],
                                                 "files": sorted(scope)}}


def summary(inv):
    """Resume lisible."""
    lines = []
    by_kind = {}
    for it in inv["items"]:
        by_kind.setdefault(it["kind"], []).append(it)
    lines.append(f"Projet : {inv['root']}")
    if inv.get("scope"):
        sc = inv["scope"]
        lines.append("PERIMETRE : " + (f"modifie depuis {sc['changed_since']}" if sc["changed_since"] else "")
                     + (" " if sc["changed_since"] and sc["paths"] else "")
                     + (f"dans {', '.join(sc['paths'])}" if sc["paths"] else "") + f" ({len(sc['files'])} fichier(s))")
    lines.append(f"Fichiers lus : {len(inv['files'])}")
    for kind in ("file", "class", "function", "method", "inner", "route", "target", "test_file", "test", "config", "doc"):
        lst = by_kind.get(kind, [])
        if lst:
            req = sum(1 for i in lst if i["required"])
            lines.append(f"  {kind:10s} {len(lst):4d}   dont requis pour le quiz : {req}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="dossier du projet")
    ap.add_argument("--out", help="fichier JSON de sortie (sinon stdout)")
    ap.add_argument("--summary", action="store_true", help="affiche seulement un resume")
    ap.add_argument("--changed-since", help="perimetre : ce qui a change depuis cette reference git (main, un commit...)")
    ap.add_argument("--paths", nargs="+", help="perimetre : ces fichiers ou dossiers (relatifs a --root)")
    args = ap.parse_args()
    if not os.path.isdir(args.root):
        sys.exit(f"Dossier introuvable : {args.root}")
    inv = build(args.root, args.changed_since, args.paths)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(inv, f, ensure_ascii=False, indent=1)
    if args.summary or args.out:
        print(summary(inv))
    else:
        json.dump(inv, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
