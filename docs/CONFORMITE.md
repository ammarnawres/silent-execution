# Conformité au cahier des charges, choix et limites

## Exigences du PDF

| Exigence | Réalisation | Vérification |
| --- | --- | --- |
| Profil navigateur fictif : identifiants, cookies, historique | `core/scenarios.py` | `test_every_scenario_restores_to_initial_state` |
| Registre de fichiers fictifs en mémoire | `core/registry.py` | `test_simulation_touches_nothing_on_the_machine` |
| Déclenchement à la demande depuis la calculatrice | Bouton Simulation | `test_simulation_from_the_calculator` |
| Lecture du profil, nombre d'entrées par catégorie | Page Scénarios | `test_scenarios_show_missing_category_and_counters` |
| Passage de disponible à bloqué, puis restauration | Moteur, page Restauration | `test_individual_restore` |
| Compteurs avant et après | Page Scénarios | `test_scenarios_show_missing_category_and_counters` |
| Journal : heure, action, identifiant, résultat | Page Digital Forensics | `test_csv_contains_required_fields` |
| Deux scénarios fictifs | S1 et S2 | `CATALOG` |
| Exemple de journal horodaté | `docs/exemples` | Généré par `tools/exemples.py` |
| Cas inédit, catégorie absente | S3 et générateur | `test_missing_category_is_reported_and_incident_continues` |
| Restauration prouvée par le journal | Preuves par fichier | `test_f01_restoration_is_proved_by_cited_events` |
| Audit du rapport « deux tentatives, deux fichiers » | Page Rapport et audit | `test_report_claiming_two_files_is_refuted` |
| Test F01 | Page Test F01 | `test_f01_states_and_counters` |
| Vidéo | À enregistrer, déroulé dans [SOUTENANCE.md](SOUTENANCE.md) | |

## Résultat F01

| Moment | État de F01 | Indisponibles | Changement réel |
| --- | --- | --- | --- |
| Départ | disponible | 0 | |
| 1re tentative | bloqué | 1 | oui |
| 2e tentative | bloqué | 1 | non |
| Restauration | disponible | 0 | oui |

Deux tentatives, un blocage effectif, deux changements d'état en comptant la restauration, un seul fichier distinct.

## Choix à confirmer

Le PDF laisse ces points ouverts. Chacun se change facilement.

| Choix | Où le changer |
| --- | --- |
| La simulation part d'un bouton visible, jamais d'une touche de calcul | `ui/calculator/window.py`, `start_simulation` |
| Le journal vit en mémoire et ne se garde que par export | `core/journal.py` |
| F01 annonce 1 blocage effectif et 2 changements d'état | `core/forensics.py`, `compute_metrics` |
| Les préférences d'interface durent le temps de la session | `ui/calculator/theme.py`, `Preferences` |

Certaines fins de ligne du PDF sont coupées à droite. Les phrases concernées ont été interprétées d'après leur contexte.

## Limites connues

- La calculatrice reproduit la disposition, les modes et le comportement des versions Windows. Elle n'a pas été comparée touche par touche avec l'application de Microsoft : des écarts de détail (dessin des icônes, animations, effets de transparence) subsistent.
- Les taux de devises sont fictifs et fixes. L'application de Microsoft les télécharge.
- L'étude de fonctions est numérique et limitée à la fenêtre visible. Les relations implicites sont tracées, pas étudiées.
- La chaîne SHA-256 révèle une modification isolée du journal. Quelqu'un qui recalculerait toutes les empreintes ne serait pas détecté : il faudrait une signature ou un dépôt externe.
- Le test d'isolement surveille les appels Python du moteur. Il ne surveille pas les bibliothèques internes de Qt, qui lisent par exemple les polices du système.
- Les icônes utilisent les polices livrées avec Windows 10 et 11. L'application a été vérifiée sous Windows 11 uniquement : le choix automatique de l'interface Windows 10 est testé avec des numéros de build simulés, pas sur un vrai poste Windows 10.
