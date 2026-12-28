# Soutenance et vidéo

## Déroulé conseillé, environ 7 minutes

| Durée | À montrer | À dire |
| --- | --- | --- |
| 0:45 | Les deux fenêtres | L'objectif : comprendre les effets d'un rançongiciel sans aucun risque |
| 1:15 | `12,5 × 8 =`, mode Scientifique, passage de Windows 11 à Windows 10 | La calculatrice est un vrai outil. Aucune touche de calcul ne déclenche la simulation |
| 1:15 | Scénario S1, bouton Simulation, Vue d'ensemble | La lecture du profil, puis chaque fichier qui passe à bloqué |
| 0:45 | Page Restauration | Seul le dashboard a l'autorisation de restaurer |
| 1:15 | Page Test F01, étape par étape | Deux tentatives, un seul fichier indisponible |
| 0:45 | Rapport et audit avec la valeur 2, puis 1 | Le journal contredit le rapport, événement par événement |
| 0:30 | Cas inédit avec une catégorie décochée | Une catégorie absente n'arrête pas l'incident |
| 0:30 | `pytest` | Les règles d'architecture sont elles-mêmes testées |

Pour la vidéo demandée, gardez la calculatrice, le lancement, puis la chronologie dans Digital Forensics.

## Avant de commencer

- Lancez l'application une fois sur la machine de présentation, car le premier démarrage télécharge les bibliothèques.
- Passez le dashboard en thème clair si le projecteur est peu lumineux.
- Gardez `docs/exemples/rapport_F01.pdf` ouvert en secours.

## Questions probables

**Pourquoi la deuxième tentative ne compte-t-elle pas ?**
Le compteur additionne des fichiers distincts à l'état bloqué. La deuxième tentative trouve F01 déjà bloqué : l'état avant et l'état après sont identiques.

**Comment prouvez-vous que rien n'est touché sur le poste ?**
Le cœur n'importe aucun module système, ce qu'un test vérifie en lisant le code. Un second test rejoue tous les scénarios sous le hook d'audit de Python et n'observe aucune ouverture de fichier, connexion ou création de processus.

**La calculatrice peut-elle restaurer ?**
Non. Elle reçoit une façade limitée à quatre éléments : lire l'état, commencer, avancer, s'abonner. Une demande sans autorisation est refusée et journalisée.

**À quoi sert la chaîne SHA-256 ?**
Chaque ligne contient l'empreinte de la précédente. Modifier, supprimer ou déplacer une ligne rompt la chaîne. Sa limite : elle ne résiste pas à quelqu'un qui recalcule tout.

**En quoi un vrai rançongiciel diffère-t-il ?**
Il chiffre réellement les données, se propage et exfiltre. Ici, « bloqué » est une valeur dans un dictionnaire. Le projet étudie les traces et la réponse à incident.

**Quelles défenses réelles en tirer ?**
Des sauvegardes hors ligne testées, le moindre privilège, la surveillance des modifications massives de fichiers et des journaux conservés hors du poste.
