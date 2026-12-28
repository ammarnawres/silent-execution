# SILENT EXECUTION : Cyber Incident Simulator

Application Python de bureau qui rejoue les effets d'un rançongiciel sur des **données entièrement fictives, en mémoire**. Une calculatrice fonctionnelle déclenche l'incident. Un SOC Dashboard le pilote, l'analyse et restaure les fichiers.

![Vue d'ensemble du dashboard](docs/captures/dashboard_vue_ensemble.png)

## Démarrer

Prérequis : Windows 10 ou 11 et Python 3.11 ou plus récent.

Double-cliquez sur `lancer.bat`. Le premier lancement prépare l'environnement et télécharge deux bibliothèques, PySide6 et mpmath. Les suivants fonctionnent hors ligne.

En ligne de commande, depuis ce dossier :

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pip install --no-deps -e .
.venv\Scripts\python -m silent_execution --interface win10
```

Au démarrage, la calculatrice prend l'interface du Windows du poste, 10 ou 11. `--interface win10` ou `--interface win11` impose l'autre choix, utile pour une démonstration. L'interface se change aussi dans Paramètres.

## Tester

```powershell
.venv\Scripts\python -m pytest --cov
```

Les tests d'interface s'exécutent sans afficher de fenêtre.

## Ce que fait l'application

| Partie | Contenu |
| --- | --- |
| Calculatrice | Standard, Scientifique, Graphique, Programmeur, Calcul de la date, 13 convertisseurs, historique, mémoire, clavier, vue réduite |
| Deux interfaces | Windows 10 et Windows 11, choisie au démarrage selon le Windows du poste, chacune avec son thème, sa couleur, sa taille de texte et son espacement |
| Moteur | Registre de fichiers fictifs, profil navigateur fictif, quatre scénarios et un générateur de cas inédits |
| Digital Forensics | Journal en ajout seul, chaîné par SHA-256, filtrable, exportable en CSV et JSON |
| Test F01 | Épreuve guidée, réponses aux trois questions avec les événements cités |
| Restauration | Par fichier ou globale, uniquement depuis le dashboard |
| Rapport | Audit d'une affirmation, export PDF et HTML |

## Auteurs

Projet réalisé en binôme par Ammar Nawres et Darouaz Adem. Sujet : P4, Silent Execution, simulation d'un rançongiciel sur des données fictives.

## Reproduire la démonstration

1. Lancez `lancer.bat`. Le dashboard et la calculatrice s'ouvrent.
2. **Incident S1.** Dashboard, page Scénarios : « Charger » sur S1. Calculatrice : bouton **Simulation**. Attendu : les indisponibles passent de 0 à 6.
3. **Restauration.** Page Restauration : « Tout restaurer ». Attendu : 0 indisponible, et une preuve par fichier.
4. **Test F01.** Page Test F01 : chargez l'épreuve, puis avancez étape par étape. Attendu : 0, 1, 1, 0 fichier indisponible.
5. **Audit.** Page Rapport et audit : la valeur 2 est contredite par le journal, la valeur 1 est confirmée.
6. **Cas inédit.** Page Scénarios, carte « Cas inédit » : 3 fichiers, 1 tentative répétée, Cookies décoché. Chargez, puis lancez. Attendu : cookies absents avec 0 entrée, 3 fichiers indisponibles.

## Exemple de test

Le test F01 vérifie les états et les compteurs :

```powershell
.venv\Scripts\python -m pytest tests/test_core.py -k f01
```

Le journal correspondant est dans [docs/exemples/journal_F01.csv](docs/exemples/journal_F01.csv).

## Aide extérieure

Ce projet a été réalisé avec l'aide d'une IA. Elle a servi à écrire le code, les tests, la documentation.

## Documentation

- [Guide d'utilisation](docs/GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Conformité au cahier des charges, choix et limites](docs/CONFORMITE.md)
- [Préparation de la soutenance et de la vidéo](docs/SOUTENANCE.md)
- [Exemples de journaux horodatés et de rapport](docs/exemples)

## Sécurité

La simulation ne lit, ne modifie, ne chiffre et ne supprime aucun fichier. Elle n'utilise ni réseau, ni processus, ni registre Windows. L'application n'écrit sur le disque que lorsque vous demandez un export, à l'emplacement que vous choisissez.
