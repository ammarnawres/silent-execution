# Architecture

## Couches

```
app.py                 composition : seul endroit où tout se croise
├── ui/dashboard       pilotage, analyse, restauration
├── ui/calculator      deux interfaces, ne connaît pas le moteur
├── infrastructure     exports volontaires, seule écriture sur disque avec le PDF ; version de Windows
├── calculator         calculs purs
└── core               domaine : registre, journal, moteur, scénarios, analyse
```

Les dépendances vont vers le bas. `core` et `calculator` n'importent ni PySide6, ni module système. `tests/test_architecture.py` relit le code source et échoue si une de ces règles est rompue.

## Modules du domaine

| Module | Rôle |
| --- | --- |
| `core/model.py` | Objets immuables : fichier, profil, événement |
| `core/registry.py` | Machine à deux états par fichier, compteur de fichiers distincts |
| `core/journal.py` | Ajout seul, horodatage UTC jamais décroissant, chaîne SHA-256 |
| `core/scenarios.py` | Scénarios et générateur de cas inédits |
| `core/engine.py` | Déroulement, restauration sous autorisation, observateurs |
| `core/forensics.py` | Mesures, preuves et audit, recalculés depuis le journal seul |

## Parcours d'un blocage

```
Bouton Simulation → IncidentTrigger → SimulationEngine.block
    → FileRegistry.set_state (état avant, état après)
    → Journal.append (empreinte)
    → observateurs → le dashboard se redessine, la calculatrice met à jour son message
```

## Décisions

**Restauration par autorisation.** Le moteur remet un seul objet `RestoreAuthority`, donné au dashboard dans `app.py`. La calculatrice reçoit `IncidentTrigger`, qui n'a aucune méthode de restauration. Une demande sans autorisation est refusée et journalisée. En Python, cette barrière protège contre une erreur de conception, pas contre du code hostile exécuté dans le même processus.

**La restauration n'est pas une étape de scénario.** Le type `Step` ne connaît que la lecture et le blocage. Un scénario ne peut donc pas restaurer par accident.

**Relancer n'est pas réinitialiser.** Rejouer un incident garde le registre en l'état. Sinon la calculatrice pourrait restaurer indirectement.

**Le registre et le journal se contrôlent mutuellement.** Le registre porte l'état courant. L'analyse ne lit que le journal. Les tests vérifient que les deux concordent.

**Le contenu du profil n'est pas journalisé.** Seul le nombre d'entrées par catégorie l'est.

**Aucun `eval`.** Le mode Graphique utilise un analyseur à descente récursive.

**Decimal et mpmath.** Les calculs gardent 50 chiffres et affichent 16 chiffres en Standard et 32 en Scientifique, ce qui évite `0,1 + 0,2 = 0,30000000000000004`.

**Interface selon le poste.** Windows 11 s'annonce comme version 10.0. `infrastructure/host.py` lit donc le numéro de build, sans fichier ni registre, et `skin_for` choisit Windows 11 à partir de 22000. `__main__.py` relie les deux : la calculatrice ne lit rien du système elle-même.

**Pas de fil d'exécution secondaire.** Des minuteries Qt rythment la lecture. Le moteur n'a donc pas de concurrence à gérer.

## Étendre

- Nouveau scénario : ajouter un `Scenario` à `CATALOG` dans `core/scenarios.py`. Il apparaît dans le dashboard et les tests paramétrés le couvrent.
- Nouvelle unité : ajouter une ligne dans `calculator/converters.py`.
- Nouvelle page du dashboard : hériter de `Page` et l'ajouter à `PAGES`.
