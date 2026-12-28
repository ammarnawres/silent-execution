# Guide d'utilisation

Au démarrage, deux fenêtres s'ouvrent : le SOC Dashboard et la calculatrice. Si vous fermez la calculatrice, le bouton « Ouvrir la calculatrice » du dashboard la rouvre.

## Rejouer un incident

1. Dans le dashboard, ouvrez **Scénarios** et cliquez sur « Charger » pour le scénario voulu.
2. Lancez l'incident avec le bouton **Simulation** de la calculatrice, ou avec « Lancer l'incident » dans le dashboard. « Étape suivante » avance pas à pas.
3. Suivez l'évolution dans **Vue d'ensemble**.
4. Ouvrez **Restauration** pour rendre un fichier disponible, ou tous.
5. Consultez **Digital Forensics** pour relire chaque action.

Les touches de calcul ne déclenchent jamais la simulation. Relancer un incident sans restaurer produit des tentatives « sans effet » : aucun fichier n'est remis à disposition par la calculatrice.

## Composer un cas inédit

Dans **Scénarios**, la carte « Cas inédit » fixe le nombre de fichiers, le nombre de tentatives répétées et le contenu du profil. Décocher une catégorie la rend absente du profil. Une catégorie cochée avec 0 entrée existe mais elle est vide : le journal distingue les deux cas.

## Lire le journal

| Champ | Signification |
| --- | --- |
| N°, heure, session | Position dans la chronologie. Chaque scénario chargé ouvre une session |
| Source | Calculatrice, dashboard ou système |
| Action, identifiant | Ce qui a été tenté, et sur quoi |
| Résultat | réussi, sans effet, catégorie absente, refusé, information |
| État | État avant et après |
| Indisponibles | Fichiers distincts indisponibles après l'événement |
| Empreintes | Celle de la ligne précédente et celle de la ligne |

Le journal disparaît à la fermeture. Exportez-le avant si vous voulez le garder. Le CSV s'ouvre directement dans Excel.

## Calculatrice

Au démarrage, l'interface est celle du Windows du poste : Windows 11 à partir du build 22000, Windows 10 en dessous. Elle se change à tout moment dans **Paramètres**.

Le menu ☰ donne accès aux modes, aux convertisseurs et aux paramètres. Agrandissez la fenêtre pour afficher l'historique et la mémoire à côté du pavé.

| Raccourci | Effet |
| --- | --- |
| Alt+1 à Alt+5 | Standard, Scientifique, Graphique, Programmeur, Date |
| Entrée, Échap, Suppr, Retour | =, C, CE, effacer un chiffre |
| F9, R, Q, @ | Signe, inverse, carré, racine carrée |
| Ctrl+M, Ctrl+R, Ctrl+P, Ctrl+Q, Ctrl+L | MS, MR, M+, M−, MC |
| Ctrl+H, Ctrl+C, Ctrl+V | Historique, copier, coller |
| S, O, T, L, N, P, Y, ! (Scientifique) | sin, cos, tan, log, ln, π, puissance, factorielle |
| F3, F4, F5 (Scientifique) | Degrés, radians, grades |
| F5 à F8 (Programmeur) | HEX, DEC, OCT, BIN |
| F12, F2, F3, F4 (Programmeur) | QWORD, DWORD, WORD, BYTE |
| &, \|, ^, ~, <, > (Programmeur) | AND, OR, XOR, NOT, décalages |

Le mode Graphique accepte `sin(x)`, `y = a x + b`, `x² + y² = 9` ou `y > x`. Les lettres autres que x, y et e deviennent des curseurs. La molette zoome et le glisser déplace la vue.
