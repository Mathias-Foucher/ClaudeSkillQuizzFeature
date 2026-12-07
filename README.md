# ClaudeSkillQuizzFeature

> A unique Claude plugin that allows you to create a quiz about a feature that you asked Claude to do, to really understand how everything is working.

Un plugin pour Claude Code qui crée, pour **n'importe quel projet de code**, un quiz interactif (une page HTML)
qui te permet de **présenter et modifier chaque partie du projet**.

Ce que contient le quiz que Claude construit :

- **Une fiche** : le projet en deux minutes (chemin d'un traitement, formats de données, erreurs, tests, commandes, décisions).
- **Un labo** (si le projet s'y prête) : un algorithme ou un format qu'on manipule pas à pas, **vérifié contre le vrai code**.
- **Un quiz** : QCM, code à trous, énigmes à saisir (réponse **calculée en exécutant le projet**), chasses au bug
  (on casse vraiment le code et on regarde quel test réagit), remise en ordre.
- **Après chaque réponse, juste ou fausse** : l'explication et **le code réel du projet** concerné (la définition ET un endroit où c'est utilisé).
- Ta progression est gardée dans le navigateur : une question est « acquise » après 2 réussites de suite.

## Un quiz sur un endroit précis (une fonctionnalité, une branche)

> Fais-moi un quiz sur la fonctionnalité que je viens de développer sur cette branche.

Claude compare la branche à `main` (ou à ce que tu indiques), ne garde que ce qui a changé, et pose des questions sur
**ce qui a changé et pourquoi**, ce qui n'a pas changé, ce qui pourrait casser (les appelants du code modifié), et ce
que protège chaque test ajouté. Il montre l'**ancien code à côté du nouveau** et peut comparer les deux versions en les
exécutant. La couverture n'est contrôlée que sur le périmètre. Exemple complet : `exemples/portee-algorithme/`.

Tu peux aussi limiter à des dossiers : « un quiz sur le dossier `src/payment` ».

## Pourquoi il est fiable

Le plugin ne se contente pas de « générer des questions ». Il contrôle son travail avec des outils :

| Contrôle | Ce que ça garantit |
|---|---|
| `inventory.py` + `check_quiz.py` | Chaque fichier, classe, fonction, route, commande de build et fichier de test du projet est couvert (chiffres à l'appui) |
| `src`, `show`, extraits lus dans les fichiers | Chaque fait a sa preuve ; le code affiché n'est jamais recopié de mémoire |
| `verify` (`--run-verify`) | Les réponses des énigmes sont obtenues en lançant le vrai code |
| `mutate.py` | Les chasses au bug sont mesurées sur une copie du projet, jamais devinées |
| Rang de longueur des bonnes réponses | On ne peut pas réussir en choisissant « la plus longue » |
| Nombre de questions | Un avertissement si le quiz est trop long : on garde l'essentiel |
| `smoke_test.js` | Toutes les questions de tous les types marchent dans un vrai navigateur |
| Agent `auditeur-de-quiz` | Une relecture indépendante, qui cherche les réponses fausses ou ambiguës |

## Installer

Dans un terminal (le dépôt doit être accessible avec ton compte GitHub) :

```shell
claude plugin marketplace add Mathias-Foucher/ClaudeSkillQuizzFeature
claude plugin install quiz-projet@quiz-plugin
```

Relance Claude Code ou tape `/reload-plugins`. Mise à jour plus tard : `claude plugin update quiz-projet`.

Depuis un clone local, le même plugin s'installe avec `claude plugin marketplace add ./ClaudeSkillQuizzFeature`.

Sans passer par un marketplace, tu peux aussi copier le dossier `plugins/quiz-projet/skills/creer-quiz/`
dans `~/.claude/skills/creer-quiz/`.

## Utiliser

Dans le dossier d'un projet, dis simplement :

> Fais-moi un quiz sur ce projet pour que je puisse le présenter à l'oral.

ou tape `/quiz-projet:creer-quiz`. Claude te pose au plus 3 questions (ton niveau, le but, la langue), explore le
projet, écrit les questions, les contrôle, construit la page, la teste et te donne le lien.

Pour **refaire** un quiz après une modification du projet, relance la même demande : le contrôle te dit quelles
questions ne correspondent plus au code.

## Ce dont il a besoin

- **Python 3.8 ou plus récent** (aucune bibliothèque à installer).
- Pour `smoke_test.js` seulement : Node.js et Playwright avec Chromium (`npm i -g playwright && npx playwright install chromium`).
  Sans eux, Claude teste la page autrement ou te le dit.
- Pour les énigmes et chasses au bug : de quoi lancer le projet (son venv, ses dépendances).

## Contenu

```
plugins/quiz-projet/
  .claude-plugin/plugin.json
  agents/auditeur-de-quiz.md          relecteur indépendant
  skills/creer-quiz/
    SKILL.md                           la démarche en 8 étapes
    references/                        format du quiz, qualité des questions, fiche et labo
    assets/template.html               la page (5 types de questions, extraits de code, mode sombre, téléphone)
    scripts/
      inventory.py                     liste ce qu'il faut couvrir (Python, JS/TS, Java, Kotlin, Go, Rust, C/C++, PHP, Ruby, shell…)
      check_quiz.py                    contrôle des questions et de la couverture
      build_quiz.py                    assemble la page
      usages.py                        où une fonction est définie et utilisée
      changes.py                       ce qu'une branche a changé, et où c'est utilisé
      mutate.py                        casse une copie du projet et dit quels tests réagissent
      smoke_test.js                    teste la page dans un navigateur
exemples/triangulator/                 un quiz complet (68 questions essentielles) : quiz.json, fiche, labo
exemples/portee-algorithme/            un quiz ciblé sur un changement (11 questions, avant/après)
```

Lancer les contrôles à la main sur l'exemple :

```shell
python3 plugins/quiz-projet/skills/creer-quiz/scripts/check_quiz.py \
  --quiz exemples/triangulator/quiz.json --root ../techniques_de_test_2025_2026-main --run-verify
```
