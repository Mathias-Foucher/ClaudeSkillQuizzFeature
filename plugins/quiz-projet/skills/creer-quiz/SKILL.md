---
name: creer-quiz
description: >-
  Crée un quiz interactif (une page HTML) pour apprendre et savoir présenter un projet de code
  ligne par ligne : questions vérifiées dans le vrai code, code à trous, énigmes dont la réponse
  est calculée en exécutant le projet, chasses au bug mesurées par mutation, extraits de code
  affichés après chaque réponse, et contrôle chiffré de la couverture du projet. À utiliser quand
  l'utilisateur veut « un quiz / un questionnaire sur mon projet », « réviser », « comprendre mon
  code », « préparer l'oral / la soutenance », « m'interroger sur ce dépôt », ou veut apprendre un
  projet qu'il n'a pas écrit lui-même. Fonctionne aussi sur un périmètre précis : « un quiz sur la
  fonctionnalité / la branche / la PR que je viens de développer », « sur ce dossier », « sur ce
  que j'ai modifié », « un quiz sur ce que tu viens de développer / sur la feature que je t'ai demandée ».
  Also: build a study quiz for any codebase, for one feature branch, or for what Claude just implemented.
---

# Créer un quiz sur un projet

L'utilisateur doit sortir du quiz capable de **présenter et modifier chaque partie du projet**. Un quiz
n'est utile que si ces quatre conditions sont vraies. Elles sont toutes vérifiées par des outils, pas
« à l'œil » :

1. **Tout est couvert** : chaque fichier, classe, fonction, route, commande de build et fichier de test
   est posé au moins une fois (`check_quiz.py` mesure et refuse).
2. **Tout est vrai** : chaque fait vient du code, avec sa source (`src`). Les extraits de code sont
   recopiés mécaniquement depuis les fichiers, jamais de mémoire. Les réponses calculées sont obtenues
   en **exécutant** le projet (`verify`).
3. **On manipule, on ne reconnaît pas seulement** : au moins 25 % d'exercices (code à trous, énigmes à
   saisir, chasses au bug, remise en ordre).
4. **Les mauvaises réponses sont plausibles** : même longueur, vraies confusions possibles. Jamais
   « Un fichier », « Rien », « Par manque de temps ».

Les outils sont dans le dossier `scripts/` de ce skill (à côté de ce fichier). Ils n'ont besoin que de
Python 3.8+ ; seul `smoke_test.js` demande Playwright. **Ne modifie jamais le projet de l'utilisateur** :
`mutate.py` travaille sur une copie.

## Étape 0 : ce qu'il faut demander (3 questions au plus, seulement si la réponse n'est pas évidente)

- **Qui apprend, avec quel bagage ?** (ex : « vient de Java/Spring, jamais fait de Python ») : sert à
  écrire des analogies (`assertThrows`, `ByteBuffer`, `@Bean`…) dans les explications.
- **Pour quoi faire ?** Oral/soutenance, reprise d'un projet, revue : règle la part de questions
  « décisions et oral » (niveau 3).
- **Langue** : celle de l'utilisateur par défaut.

Ne pose pas d'autre question. Si le projet est trop gros pour un seul quiz, propose un découpage par
dossier ou par module et commence par le cœur.

## Quiz ciblé : une fonctionnalité, une branche, un dossier

Si l'utilisateur parle d'**un endroit précis** (« la fonctionnalité que je viens de faire sur cette branche »,
« la PR », « ce module », « ce que j'ai modifié »), le quiz ne porte que sur ce périmètre. Il est plus court
(10 à 40 questions) et il insiste sur **ce qui a changé et pourquoi**. Ce qui change dans la démarche :

- **Étape 0 : le périmètre.** Pose la question seulement si elle n'est pas claire : par rapport à quelle
  référence (par défaut la branche principale du dépôt : `main`, `master` ou `develop`) et/ou quels dossiers.
  Préfère un **commit ou un tag** à un nom de branche qui bouge : le quiz doit rester vrai.
- **Étape 1 : au lieu d'explorer tout le projet**, lance
  `python <skill>/scripts/changes.py --root <projet> --base <REF> [--paths ...]`. Il liste les fichiers, les
  fonctions et classes **ajoutées ou modifiées**, les tests ajoutés ou modifiés, et **où le code modifié est
  utilisé**. Lis ensuite les fichiers modifiés en entier, les messages de commit et la description de la PR
  (`git log`, `git diff`) : le « pourquoi » est là.
- **Étape 2 : l'inventaire du périmètre** : `inventory.py ... --changed-since <REF> [--paths ...]`. Seul ce qui est
  dans le périmètre est « requis » ; le reste reste citable. Écris le périmètre dans `quiz.json`
  (`"scope": {"changed_since": "<REF>", "paths": [...]}` et `project.scope_label`) : `check_quiz.py` le relit tout seul.
- **Étape 3 : le contenu.** Questions à privilégier :
  - **Avant / après** : montre l'ancien code avec `chemin:debut-fin@<REF>` dans `show` (la page affiche « version de <REF> (avant) »).
  - **Pourquoi** ce changement, et **ce qui n'a pas changé** (comportement conservé, signature, API publique).
  - **Qu'est-ce qui pourrait casser** : les appelants listés par `changes.py`.
  - **Que protège chaque test ajouté** : chasse au bug avec `mutate.py` sur le **nouveau** code.
  - **Cas limites** que le changement gère.
  - Pour une refonte : **compare l'ancien et le nouveau comportement en exécutant les deux** (l'ancienne version
    se lit avec `git show <REF>:./chemin`). Exemple : `exemples/portee-algorithme/`.
- **Taille** : environ 4 questions par fonction ou classe modifiée, 2 par fichier modifié, 2 par fichier de test
  modifié. Pas 150 questions pour 3 fichiers. Au plus 25 % de questions de contexte hors périmètre.
- **Fiche et labo** : en général aucun. Une courte fiche « ce qui a changé » suffit si elle aide.
- Les contrôles (étapes 4 à 8) sont les mêmes ; la couverture ne porte que sur le périmètre.

### Cas fréquent : la fonctionnalité vient d'être développée par Claude, dans cette session

L'utilisateur veut **comprendre ce qu'il a demandé et ce qui a été écrit** (« fais-moi un quiz sur ce que tu viens de
faire »). Dans ce cas :

- La base de comparaison est l'état **avant le travail** : le dernier commit avant tes modifications (`HEAD` si rien
  n'est encore commité, sinon le commit d'avant ou la branche principale). Les modifications **non commitées** et
  les **nouveaux fichiers** sont incluses automatiquement.
- Le « pourquoi » vient de **la demande de l'utilisateur** et des choix que tu as faits : dis-les explicitement dans les
  explications (« tu as demandé X, donc … »). Mais **vérifie chaque fait dans le code**, ne cite pas ta mémoire :
  tu peux te tromper sur ce que tu as écrit.
- Insiste sur ce que l'utilisateur doit maîtriser pour **maintenir et modifier** la fonctionnalité : le chemin des
  données, où ajouter un cas, ce qui casse si on change telle ligne (chasses au bug), les décisions et leurs alternatives.
- Pas de flatterie ni de ton scolaire : le but est qu'il puisse expliquer le code à quelqu'un d'autre.

## Étape 1 : comprendre le projet

Lis dans cet ordre : les consignes (README, sujet, énoncé), les plans/notes (PLAN, RETEX, ADR), la
structure, les points d'entrée, la config de build et de test. Lance les tests et le lint s'ils existent,
pour connaître l'état réel (**mesure** les nombres de tests et la couverture, ne les cite jamais de
mémoire). Note les décisions de conception et leurs raisons : ce sont les meilleures questions d'oral.

## Étape 2 : l'inventaire (la liste de contrôle)

```
python <skill>/scripts/inventory.py --root <projet> --summary
```

Le résumé donne le nombre d'éléments « requis » par type. Lis aussi le détail (`--out inv.json`) pour
repérer ce qui ne doit **pas** être demandé : code externe, généré, routes d'un autre service. Déclare-le
dans `quiz.json` (`"exclude": [{"id": "...", "reason": "..."}]`), avec une raison. Ne baisse pas les
seuils pour « faire passer » le contrôle.

## Étape 3 : écrire `quiz.json`

Format complet : `references/format-quiz.md`. Règles de contenu : `references/qualite-des-questions.md`
(à lire avant d'écrire). L'essentiel :

- **Catégories** adaptées au projet (par exemple : le projet, architecture, format des données,
  algorithme, API et erreurs, tests, outils, lignes de code, décisions et oral). 4 questions au moins par catégorie.
- **Niveaux** : 1 = bases (30 %), 2 = comprendre (45 %), 3 = oral / pièges / raisons (25 %).
- **Types** : `qcm`, `vf` (rare, 12 % au plus, avec `show` obligatoire), `trou` (code à trous),
  `saisie` (réponse à écrire, avec `verify`), `ordre` (remettre des étapes dans l'ordre).
- **Étiquettes** (`tag`) : `enigme` (cas concret à calculer), `bug` (casse le code et demande quel test réagit).
- **Chaque question** a : `src` (fichier:ligne qui la prouve), `show` (1 à 3 extraits : **où la chose est
  définie ET où elle est utilisée**, cherche l'usage avec `scripts/usages.py --name X --refs`), `covers`
  (identifiants de l'inventaire), `why` (l'explication : pourquoi, pas seulement quoi).
- **La bonne réponse est toujours la première** de `options` ; elle est mélangée à l'affichage.
- **Code à trous** : le code reconstitué avec les bonnes options doit exister **tel quel** dans le projet
  (le contrôle le vérifie). Un blanc = un concept (un opérateur, un nom de méthode, un nombre), pas une ligne entière.
- **Énigmes et saisies** : écris le `verify` (commande qui lance le vrai code et affiche la réponse) et
  mets cette même valeur dans `answers[0]`. N'invente jamais la réponse.
- **Chasses au bug** : utilise `scripts/mutate.py` (casse une copie, lance les tests, donne les tests en
  échec). La bonne réponse est ce que l'outil mesure.
- **Au moins une question sur chaque fichier de test** : « que protège ce test ? », « quelle erreur
  dans le code ferait échouer ce test ? ».
- **Au moins une question par erreur/exception** : où elle est levée, où elle est attrapée, ce que
  l'utilisateur final voit (code HTTP, message).

**Taille : l'essentiel d'abord.** Vise **1 à 2 questions par élément à couvrir** (environ 60 à 70 pour un petit
projet, 40 éléments), jamais plus de 80 sans accord explicite. Un quiz qu'on ne finit pas n'apprend rien : un
premier essai à 197 questions a dû être ramené à 68. Garde, par ordre de valeur : les exercices (trou, énigme,
chasse au bug, ordre), les « pourquoi » et les décisions, le chemin d'un traitement, les cas d'erreur, une question
par fichier de test. Retire : le vocabulaire pur, les doublons, les micro-questions sur une ligne déjà vue dans un
code à trous. Propose d'ajouter des questions seulement si l'utilisateur en veut plus.

Fais-le par blocs (une catégorie à la fois), en lançant le contrôle entre les blocs.

## Étape 4 : contrôler jusqu'à zéro erreur, zéro avertissement

```
python <skill>/scripts/check_quiz.py --quiz quiz.json --root <projet> --run-verify
```

Si le projet a besoin d'un environnement (venv, node_modules), active-le avant : les commandes `verify`
lancent le vrai code. Le contrôle vérifie : structure, unicité, extraits de code réels, intervalles de
lignes, longueur des bonnes réponses (biais), doublons, équilibre des niveaux et des types, part
d'exercices, et **couverture** (code de sortie 1 = erreurs, 2 = couverture insuffisante).

Un avertissement se corrige, ou se justifie explicitement (`"allow": ["similar"]` pour des choix proches
voulus, ex. `GET` / `POST`). Ne désactive pas un contrôle pour avoir un résultat propre.

Quand le contrôle liste des éléments non couverts, **ajoute de vraies questions**, d'un autre type que
les précédentes sur le même élément si l'élément est important. N'ajoute pas un mot dans une explication
pour déclencher la détection automatique.

## Étape 5 : l'audit indépendant

Le contrôle mécanique ne voit ni une réponse ambiguë ni une explication fausse. Lance l'agent
`auditeur-de-quiz` (fourni par ce plugin) par blocs d'environ 40 questions, en lui donnant le chemin de
`quiz.json` et du projet. Corrige ce qu'il signale (réponse fausse ou double, question triviale ou
ambiguë, distracteur absurde, explication qui ne prouve pas la réponse). Si l'agent n'est pas disponible,
relis toi-même chaque question en cherchant sa preuve dans `src`.

## Étape 6 (recommandée) : la fiche et le labo

- **Fiche** (`fiche.html`, HTML simple) : le projet en deux minutes : chemin d'une requête ou d'un
  traitement, formats de données en schéma, tableau des erreurs, carte des tests, commandes, décisions à
  savoir défendre. Les composants (`.card`, `.flow`, `.layer`, `table`, `pre.code`) sont décrits dans
  `references/fiche-et-labo.md`.
- **Labo** (`labo.html` + `labo.js`) : seulement si le projet contient un algorithme ou un format
  qu'on comprend mieux en le manipulant. Le JavaScript doit être une **copie fidèle** du code du projet, et
  tu dois la **vérifier contre le vrai code** sur des centaines d'entrées (méthode dans
  `references/fiche-et-labo.md`). Une copie non vérifiée enseigne des choses fausses.

## Étape 7 : construire, tester, publier

```
python <skill>/scripts/build_quiz.py --quiz quiz.json --root <projet> --out quiz.html \
       [--fiche fiche.html] [--labo-html labo.html --labo-js labo.js] [--css extra.css]
node   <skill>/scripts/smoke_test.js quiz.html --screenshots shots/
```

`smoke_test.js` répond à toutes les questions de tous les types dans un vrai navigateur et vérifie les
verdicts, les extraits de code, l'écran de fin et l'absence de défilement horizontal sur téléphone.
Regarde au moins une capture (question, code à trous, version téléphone, mode sombre).

Publication : si l'outil Artifact est disponible, publie `quiz.html` (titre « Quiz <Nom du projet> », une
icône `quiz`). Sinon, enregistre-le dans le projet (par exemple `docs/quiz.html`) **sans le committer** sans
accord. Un deuxième quiz pour un autre projet est un autre artefact.

## Étape 8 : le compte rendu à l'utilisateur

Dis, avec les chiffres du contrôle : le nombre de questions et leur répartition (types, niveaux), la
couverture (X sur Y par catégorie d'élément), ce qui est exclu et pourquoi, ce qui est vérifié par
exécution, et les **limites** (ce que le quiz ne couvre pas, ce qu'il suppose). Explique comment s'en
servir : fiche, puis labo, puis quiz en « ordre du cours », puis seulement les erreurs.

## Pièges déjà rencontrés (ne les refais pas)

- **Longueur de la bonne réponse** : sur un premier quiz, 91 % des QCM avaient la bonne réponse la plus
  longue. La « correction » qui consiste à rallonger d'un mot la mauvaise réponse la plus proche est
  **pire que rien** : la bonne réponse devient la deuxième plus longue (89 % des QCM parmi les deux plus
  longues, hasard : 50 %), donc toujours devinable. Ce qui marche : écrire des bonnes réponses **courtes**
  (le détail va dans `why`, affiché après la réponse) et des mauvaises détaillées, puis viser un rang de la
  bonne réponse (par longueur) réparti à 25 % sur chacune des 4 positions et une longueur moyenne à ±8 % des
  mauvaises. `check_quiz.py` mesure ce rang ; ne contourne pas la mesure, change le contenu.
- **Extrait de code inexact** : une docstring oubliée dans un extrait suffit à le rendre faux. Le
  contrôle le détecte ; ne recopie jamais à la main, utilise `show`.
- **Mutation avec cache périmé** : un ancien fichier compilé (`.pyc`) peut masquer une mutation. `mutate.py`
  travaille sur une copie sans cache.
- **Ligatures de police** (`>=` affiché `≥`) : déjà désactivées dans le modèle. Garde-le si tu le modifies.
- **Chiffres de mémoire** (nombre de tests, couverture) : mesure-les, ils changent.
- **Question qui n'a pas de preuve dans le code** (culture générale) : à limiter ; si elle sert à
  expliquer un concept nécessaire pour lire le code, rattache-la à la ligne qui l'utilise.
- **Quiz ciblé : base qui bouge.** Si `changed_since` est un nom de branche, le périmètre change à chaque
  commit. Utilise un hash de commit ou un tag, et dis à l'utilisateur de refaire le quiz après une grosse évolution.
- **Code « avant » invalide** : `chemin:a-b@REF` est vérifié contre l'ancienne version ; une plage de lignes
  valable aujourd'hui peut ne plus l'être à cette version.
- **Nom de fichier ou de fonction cité dans une question** : il doit exister (le contrôle le vérifie via
  `covers`/`src`). Si le projet change, relance le contrôle.
