# Écrire des questions vraiment utiles

Une question est utile si, après y avoir répondu, la personne **comprend mieux une ligne précise du projet**
et sait la réexpliquer. Un quiz de culture générale sur la techno ne l'est pas.

## 1. Ce qu'on doit pouvoir faire après le quiz

Chaque catégorie de question vise une capacité, utile le jour de la présentation :

| Capacité | Exemple de question |
|---|---|
| Dire à quoi sert un fichier / une couche | « Où se trouvent les routes ? » |
| Suivre un chemin de bout en bout | Remettre dans l'ordre le parcours d'une requête |
| Lire une ligne | « Que fait cette ligne ? » (avec la vraie ligne) |
| Compléter / écrire | Code à trous, saisie |
| Prévoir un résultat | « Combien d'octets ? », « Quel code HTTP ? » (calculé en exécutant le code) |
| Justifier un choix | « Pourquoi liste vide plutôt qu'erreur ? » |
| Trouver où changer quelque chose | « Où est construite l'URL ? » |
| Savoir ce que protège un test | « Quel test échoue si je retire cette condition ? » |
| Connaître les limites | « Quelle est une limite connue du projet ? » |

## 2. Quoi poser sur chaque élément (liste de contrôle par type d'élément)

- **Fichier source** : son rôle, sa couche, qui l'appelle (1 question au moins).
- **Fonction / méthode** : à quoi elle sert, ce qu'elle renvoie, **un cas limite**, **une erreur qu'elle lève**,
  où on l'appelle. Les fonctions de plus de 10 lignes méritent 2 types de questions différents.
- **Classe / structure de données** : ce qu'elle contient, pourquoi cette forme (immuable ? hashable ?).
- **Erreur / exception** : où elle est levée, où elle est attrapée, ce que l'utilisateur final voit.
  Si une erreur traverse plusieurs couches, remets les étapes dans l'ordre (`ordre`).
- **Route / endpoint** : le chemin, la méthode, chaque code de réponse et sa cause.
- **Cible de build / commande** : ce qu'elle lance, quand elle échoue, ce qu'elle produit.
- **Fichier de test** : ce qu'il protège ; une chasse au bug qui le fait échouer ; pourquoi ce test existe (souvent : un défaut trouvé).
- **Configuration** : l'effet de chaque réglage non évident (seuil, chemin, option).
- **Format de données / protocole** : taille, ordre des octets, exemple concret calculé.
- **Décision de conception** : l'alternative écartée et la raison (niveau 3).

## 3. Les niveaux

- **1 bases** : vocabulaire, rôle des fichiers, valeurs lues dans le code. Réponse trouvable en lisant le code une fois.
- **2 comprendre** : mécanisme, enchaînement, effet d'une ligne, calcul simple.
- **3 oral** : « pourquoi », compromis, limites, « que se passe-t-il si… », chasses au bug, questions de jury.

## 4. Les mauvaises réponses (distracteurs)

C'est la partie qui fait la qualité d'un QCM. Règles :

1. **Même nature et même longueur** que la bonne (à 20 % près), et **un rang de longueur réparti** : la bonne
   réponse doit être la plus longue dans ~25 % des QCM, la 2e dans ~25 %, la 3e dans ~25 %, la plus courte dans
   ~25 %. Un lecteur malin choisit la plus longue, ou « une des deux plus longues » : si ça marche, la
   question mesure sa ruse, pas sa compréhension. Rallonger d'un mot la mauvaise réponse voisine ne règle rien
   (la bonne devient 2e plus longue) : écris des bonnes réponses **courtes** (le détail va dans `why`) et des
   mauvaises plus détaillées, en alternant. Le contrôle mesure le rang, pas seulement « la plus longue ».
2. **Une vraie confusion** : l'erreur qu'un débutant ferait, ou la valeur voisine (404 / 400 / 503), l'autre
   exception du projet, l'autre fichier de la même couche, la fonction qui fait presque la même chose.
3. **Fausse sans ambiguïté** : si une mauvaise réponse peut se défendre, la question est mauvaise.
4. Pas de « Toutes les réponses », « Aucune de ces réponses », de blague, de réponse absurde (« Un fichier »).
5. Pas de double négation ni d'énoncé négatif (« Laquelle n'est pas… »), sauf si c'est le sujet.
6. Pas de chiffre rond évident (la bonne réponse n'est pas toujours la valeur « du milieu »).

Mauvais (vu dans un premier quiz) : « Que fait cette ligne ? » → « Elle trie les indices selon x puis y » /
« Un fichier » / « Rien » / « Une fonction ». Bon : les trois autres sont d'autres tris plausibles (selon y,
selon l'indice d'origine, avec suppression des doublons).

## 5. Les exercices (au moins 25 % du quiz)

- **Code à trous** : choisis un morceau de logique (condition, opérateur, nom de méthode, constante), pas une
  syntaxe triviale. Un blanc = un concept. Les mauvaises options sont les erreurs classiques (`<` / `>` / `<=`).
- **Énigme** : un cas concret dont la réponse est **calculée** (taille en octets, nombre d'éléments, code de
  réponse, valeur renvoyée). Écris le `verify`. Une énigme qu'on peut résoudre de tête avec la règle du
  cours est la meilleure : elle prouve qu'on l'a comprise.
- **Chasse au bug** : « Je remplace A par B. Quel test échoue ? ». Options = vrais noms de tests du même
  fichier. Mesure avec `mutate.py` ; ne devine jamais. C'est la question qui apprend le mieux ce que protège
  chaque test. Si une modification n'est détectée par aucun test, c'est un trou dans les tests : signale-le à
  l'utilisateur plutôt que d'en faire une question.
- **Remettre dans l'ordre** : pour un chemin, un protocole, une démarche. 3 à 7 étapes, dans l'ordre réel du code.

## 6. Les explications (`why`) et les extraits (`show`)

- L'explication dit **pourquoi**, pas seulement ce qui est juste. Elle sert aussi quand on a eu juste.
- Elle relie à une ligne : l'extrait s'affiche juste en dessous.
- `show` : montre la définition **et** un endroit où c'est utilisé. Trouve l'usage avec
  `scripts/usages.py --root <projet> --name <nom> --refs`. Pour un vrai/faux, c'est obligatoire.
- Pas de numéro de ligne dans le texte d'une question (le code bouge) : cite le nom de la fonction.

## 7. Les analogies

Ajoute dans `why` ou dans l'énoncé (entre `~...~` pour le code) l'équivalent de ce que la personne connaît déjà
(ex : « `pytest.raises` ≈ `assertThrows` », « `@dataclass(frozen=True)` ≈ un `record` Java »). Une analogie par
concept, pas dix par question.

## 8. Quotas à viser

| Quoi | Cible |
|---|---|
| Niveaux 1 / 2 / 3 | 30 % / 45 % / 25 % |
| Exercices (trou, saisie, ordre, énigme, bug) | 25 % au moins |
| Questions sur du vrai code | 20 % au moins |
| Vrai/faux | 12 % au plus |
| Rang de longueur de la bonne réponse (QCM) | ~25 % sur chaque position ; longueur moyenne à ±8 % des mauvaises |
| Par catégorie | 4 questions au moins |
| Éléments « requis » couverts | 100 % des fichiers, tests, routes, cibles ; 90 % des fonctions et classes |

Ces quotas sont contrôlés par `check_quiz.py`. Si un quota paraît absurde pour un projet donné, discute-le avec
l'utilisateur au lieu de le contourner.

## 9. Anti-modèles à éviter

- Question dont la réponse est un simple nom (« Quelle fonction… ? ») sans raison de la connaître.
- Question piège sur un détail que personne ne retiendrait (numéro de version, nombre de lignes d'un fichier).
- Deux questions qui testent la même chose avec d'autres mots (le contrôle signale les doublons).
- Question qui se répond avec l'énoncé de la suivante.
- Explication qui répète la bonne réponse sans rien ajouter.
- Fait non vérifié : « le projet fait X » alors qu'on ne l'a pas lu dans le code.
