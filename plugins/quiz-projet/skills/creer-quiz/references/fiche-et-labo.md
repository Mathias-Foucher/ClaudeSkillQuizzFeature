# La fiche et le labo

Deux onglets facultatifs, à placer **avant** le quiz : on lit la fiche, on manipule dans le labo, puis on répond.
Ils sont fournis à `build_quiz.py` sous forme de fichiers (`--fiche`, `--labo-html`, `--labo-js`, `--css`).
L'exemple complet est dans `exemples/triangulator/` (à la racine du plugin).

## La fiche (`fiche.html`)

Du HTML simple, sans `<html>` ni `<body>`. Le modèle fournit ces classes :

- `.card` : une carte. Une section = une carte avec un `<h2>`.
- `.flow` : liste numérotée d'étapes. `<ol class="flow"><li><span class="n">1</span><div><b>Titre</b> texte <span class="layer">couche/fichier</span></div></li></ol>`.
- `.layer` : petite étiquette (couche ou fichier) ; `.mono` / `code` : police mono.
- `table` : tableaux (englobe-les dans `<div class="scroll">`).
- `pre.code` : bloc de code.
- `.muted`, `.small`, `.grid2` (colonnes qui s'empilent sur téléphone).

Contenu conseillé, dans cet ordre :

1. **Ce que fait le projet** en 3 phrases (pour qui, quoi, et ce qui est hors du projet).
2. **Le chemin d'un traitement** (requête, commande, donnée) en étapes numérotées, avec le fichier de chaque étape.
3. **Les formats de données / protocoles**, en schéma (les octets, les champs), avec un exemple chiffré.
4. **L'algorithme ou la logique centrale** en 5 phrases au plus.
5. **Le tableau des erreurs** (situation, code, message).
6. **La carte des tests** (fichier, ce qu'il vérifie) et les chiffres **mesurés** (nombre de tests, couverture).
7. **Les commandes** (lancer, tester, linter, documenter).
8. **Les décisions à savoir défendre** et les **limites connues**.

Les chiffres et les noms viennent du projet réel : vérifie-les, ne les écris pas de mémoire.

## Le labo (`labo.html` + `labo.js`)

À faire seulement si une partie du projet se comprend mieux en la manipulant : un algorithme qu'on peut dérouler
pas à pas, un format binaire qu'on peut encoder à la main, un parseur, une machine à états, une règle métier avec
des cas limites. Si rien de tel n'existe, n'en fais pas.

Règles :

1. **Copie fidèle.** Le JS reproduit la logique du projet ligne à ligne, avec les mêmes noms quand c'est possible.
2. **Vérifiée contre le vrai code.** Tant que ce n'est pas fait, le labo n'est pas publiable.
3. **Une idée par outil.** Un dessin interactif avec le pas à pas, un encodeur d'octets : deux petits outils valent mieux qu'un gros.
4. **Des exemples prêts** (cas normaux et cas limites : vide, doublon, alignés, trop court…) et un bouton « effacer ».
5. **Accessible** : boutons réels, texte d'explication à chaque étape (`aria-live="polite"`), contrôle au clavier.

Le modèle fournit déjà `$()` (getElementById), `esc()` (échappement), `fmt()` (`~code~` → `<code>`),
`shuffle()`. Ton JS est inséré tel quel dans la page, **après** le moteur du quiz : ne redéclare pas ces noms.
Pas de bibliothèque externe sauf cdnjs (version exacte, vieille de deux semaines au moins).

### Vérifier la copie JavaScript contre le vrai code (méthode)

1. Écris un script du projet qui génère ~300 cas variés (au hasard avec une graine fixe, mais aussi les cas
   limites : vide, un seul élément, doublons, alignés) et, pour chacun, la **sortie du vrai code** (JSON).
2. Charge la page dans Playwright, exécute ta copie JS sur les mêmes entrées, compare **exactement**.
3. Exige 0 différence. Une seule différence = ta copie est fausse (ou le code a un comportement que tu as mal lu :
   c'est une information précieuse sur le projet).

Squelette (adapté de l'exemple `exemples/triangulator`) :

```python
# gen_cases.py : sortie du vrai code
import json, random
from mon_projet import ma_fonction
random.seed(7)
cases = [{"in": entree, "out": ma_fonction(entree)} for entree in generer_entrees()]
print(json.dumps(cases))
```
```js
// compare.js : copie JS contre vrai code
const cases = JSON.parse(fs.readFileSync('cases.json'));
const bad = await page.evaluate((cases) => cases.filter(c => JSON.stringify(maFonctionJS(c.in)) !== JSON.stringify(c.out)).length, cases);
console.log('differences :', bad);  // doit afficher 0
```

## Le CSS supplémentaire (`--css`)

Pour les styles propres à ta fiche et à ton labo. Utilise les jetons de couleur du modèle (`var(--accent)`,
`var(--line)`, `var(--surface)`, `var(--good)`, `var(--bad)`…) : ils changent automatiquement en mode sombre.
Ne mets **jamais** de couleur en dur.
