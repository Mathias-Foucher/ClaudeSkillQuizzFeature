# Format de `quiz.json`

Un seul fichier JSON décrit tout le quiz. `check_quiz.py` le contrôle, `build_quiz.py` le transforme en page.

```json
{
  "project": { "name": "Triangulator", "slug": "triangulator", "tagline": "Phrase d'accroche sous le titre." },
  "categories": [ { "id": "algo", "name": "Algorithme" } ],
  "exclude": [ { "id": "route:POST /pointset", "reason": "Route d'un autre service, pas implémentée ici." } ],
  "extra_items": [ { "id": "decision:liste-vide", "name": "Moins de 3 points : liste vide" } ],
  "questions": [ ... ]
}
```

- `scope` (quiz ciblé) : `{"changed_since": "<commit, tag ou branche>", "paths": ["dossier/", "fichier.py"]}`.
  Les deux champs sont facultatifs et se combinent. `check_quiz.py` relit ce périmètre tout seul.
- `project.scope_label` : phrase affichée sous le titre (ex : « Périmètre : branche login, modifiée depuis main »).
- `project.slug` : lettres/chiffres/tirets. Sert de clé pour mémoriser la progression dans le navigateur.
- `exclude` : éléments de l'inventaire qu'on ne demande pas, **avec une raison**.
- `extra_items` : éléments à couvrir qui ne sont pas du code (une décision, un concept). Une question les
  couvre avec `"covers": ["decision:liste-vide"]`.

## Champs communs à toutes les questions

| Champ | Obligatoire | Rôle |
|---|---|---|
| `id` | oui | Unique et stable (`algo-3`). La progression de l'utilisateur est liée à cet id : ne le change pas. |
| `cat` | oui | Un `id` de catégorie. |
| `level` | non (2) | 1 bases, 2 comprendre, 3 oral. |
| `type` | non (`qcm`) | `qcm`, `vf`, `trou`, `saisie`, `ordre`. |
| `tag` | non | `enigme` (cas concret à calculer) ou `bug` (on casse le code). Affiché en badge. |
| `q` | oui | L'énoncé. `~code~` met en police mono. |
| `why` | oui | Explication (30 caractères au moins) : le **pourquoi**. Affichée après la réponse, juste ou fausse. |
| `src` | oui* | `chemin:ligne` qui prouve la réponse. *Sauf `"general": true` (culture générale, à éviter). |
| `show` | conseillé (obligatoire pour `vf`) | 1 à 3 extraits `chemin:debut-fin` (40 lignes au plus). Suffixe `@REF` (`chemin:6-8@main`) = **ancienne version** du fichier (avant/après). Lus dans le projet à la construction. Montre la **définition ET un usage**. |
| `covers` | non | Identifiants de l'inventaire couverts (voir ci-dessous). Complète la détection automatique par nom. |
| `code` | non | Code affiché dans l'énoncé (doit exister dans le projet). Obligatoire pour `trou`. |
| `verify` | `saisie`, `enigme`, `bug` | `{"cmd": "...", "expect": "..."}` : lancé avec `--run-verify`. |
| `allow` | non | `["similar"]` : autorise des choix volontairement proches. |

Identifiants de l'inventaire (`covers`) : un fichier = son chemin ; un symbole = `chemin::Classe.methode` ;
une cible de build = `make:lint` ou `script:test` ; une route = `route:GET /chemin/{id}` ; un fichier de
test = son chemin. `inventory.py --out inv.json` les liste tous.

## Par type

### `qcm` : choix multiple
```json
{ "id": "api-3", "cat": "api", "level": 1, "type": "qcm",
  "q": "Le PointSetManager répond 404. Que répond le Triangulator ?",
  "options": ["404, code POINT_SET_NOT_FOUND", "400, code INVALID_POINT_SET_ID",
              "500, code TRIANGULATION_FAILED", "503, code POINT_SET_MANAGER_UNAVAILABLE"],
  "why": "Le client HTTP transforme le 404 en PointSetNotFoundError, puis le controller en réponse 404.",
  "src": "triangulator/infrastructure/controller/triangulation_controller.py:33",
  "show": ["triangulator/infrastructure/client/point_set_manager_client.py:25-30"] }
```
3 à 5 `options`, **la bonne en premier** (mélangée à l'affichage).

### `vf` : vrai/faux (rare)
```json
{ "type": "vf", "q": "Un PointSet de 2 points occupe 20 octets.", "truth": true,
  "show": ["triangulator/domain/binary_codec.py:35-41"], ... }
```
`show` obligatoire : on doit voir le code concerné.

### `trou` : code à trous
```json
{ "type": "trou", "q": "Complète la boucle du contour du bas.",
  "code": "while len(bas) >= 2 and produit_vectoriel(points, bas[-2], bas[-1], p) ___1___ 0:\n    bas.___2___()",
  "blanks": [ { "options": ["<", ">", "==", "<="] }, { "options": ["pop", "append", "remove", "clear"] } ], ... }
```
Marqueurs `___1___`, `___2___`… dans l'ordre. Dans chaque blanc, **la bonne option en premier**. 1 à 4 blancs.
Le code reconstitué doit exister dans le projet (espaces ignorés).

### `saisie` : réponse à écrire
```json
{ "type": "saisie", "tag": "enigme",
  "q": "Un Triangles contient 3 points et 1 triangle. Combien d'octets ?",
  "answers": ["44"],
  "verify": { "cmd": "python -c \"...print(len(...))\"", "expect": "44" }, ... }
```
`answers` : formes acceptées (casse et espaces ignorés ; `1,5` = `1.5`). `verify.expect` = `answers[0]`.
Commandes longues : un script en *heredoc* (`python - <<'EOF' ... EOF`) est plus lisible.

### `ordre` : remettre dans l'ordre
```json
{ "type": "ordre", "q": "Remets dans l'ordre le chemin d'une requête.",
  "items": ["Le controller vérifie l'id", "Le service demande le PointSet", "Le client appelle le gestionnaire"], ... }
```
3 à 7 étapes, **dans le bon ordre** (mélangées à l'affichage).

### Chasse au bug (`tag: "bug"`)
Un `qcm` dont les options sont des noms de tests réels. `verify.cmd` lance `mutate.py` (voir plus bas) :
```json
"verify": { "cmd": "python {{SCRIPTS}}/mutate.py --root {{ROOT}} --file src/a.py --old 'if x:' --new 'if True:' --cmd 'python -m pytest -q' --report names | sed 's/.*:://'",
            "expect": "test_cas_limite" }
```
`{{SCRIPTS}}` = dossier des outils, `{{ROOT}}` = dossier du projet (remplacés par `check_quiz.py`).
`--report names` liste les tests en échec ; `count` donne leur nombre ; `detected` dit DETECTEE / NON DETECTEE.

## Variables dans les commandes `verify`
`{{SCRIPTS}}`, `{{ROOT}}`. La commande s'exécute dans le dossier du projet, avec le même `PATH` que toi :
active l'environnement (venv, nvm) avant de lancer `check_quiz.py --run-verify`.
