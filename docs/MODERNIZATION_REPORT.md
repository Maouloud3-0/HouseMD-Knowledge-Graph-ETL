# Rapport de modernisation

## Périmètre

Le dossier académique original `SAE 5.02` a été conservé intact. Le nouveau dépôt reprend les
six tables utiles à la modélisation de *House M.D.* et les transforme automatiquement en :

- une base relationnelle SQLite ;
- un bundle de graphe JSON ;
- un graphe Neo4j importable ;
- une visualisation D3 locale.

Le projet académique initial a été réalisé dans le cadre de la SAÉ. La restructuration, les
tests, le schéma SQLite et la vue D3 ont ensuite été réalisés avec une assistance de
développement par IA, sous la direction du propriétaire du dépôt.

## Corrections et décisions

| Problème observé | Solution retenue | Pourquoi |
| --- | --- | --- |
| Trois scripts Neo4j répétés | Un ETL et un chargeur Neo4j séparés | Distinguer transformation et chargement |
| Mots de passe inscrits dans le code | Variables d'environnement et `.env.example` | Ne publier aucun secret |
| Chemins Windows personnels | Arguments CLI et chemins relatifs | Exécution sur une autre machine |
| `CREATE` exécuté ligne par ligne | `UNWIND`, paramètres et `MERGE` | Import plus rapide, sûr et idempotent |
| Noms de propriétés construits dynamiquement | Schéma de graphe explicitement autorisé | Éviter les requêtes fragiles et l'injection Cypher |
| Aucune contrainte Neo4j | Contraintes d'unicité `IF NOT EXISTS` | Protéger l'identité des nœuds |
| Fichiers CSV intermédiaires nombreux | Six sources canoniques seulement | Réduire les ambiguïtés de version |
| Identifiant médical `8` partagé par Eric Foreman et Martha Masters | Rapprochement avec la table centrale par nom complet | Restaurer 21 personnages médecins distincts |
| Un CSV vide et un script financier hors sujet | Exclusion du dépôt | Garder un périmètre cohérent |
| Modèle relationnel seulement stocké en `.Loo` | Schéma SQL versionné et base SQLite générée | Rendre la partie SQL exécutable |
| Relation `Jouer` créée par simple égalité d'année | Relation `ACTIVE_DURING` vers la saison, marquée comme inférée | Ne pas inventer des apparitions épisode par épisode |
| Visualisation seulement prouvée par captures Neo4j Browser | Vue D3 légère alimentée par le même JSON | Fournir une visualisation reproductible |
| Scraping annoncé mais code d'acquisition absent | Début explicite du pipeline aux snapshots CSV | Ne pas prétendre reproduire une étape indisponible |

## Vérifications

- validation des colonnes attendues dans les six CSV ;
- contrôle des clés étrangères entre épisodes et saisons ;
- validation SQLite avec `PRAGMA foreign_key_check` ;
- contrôle que chaque relation JSON possède deux nœuds existants ;
- tests empêchant l'apparition d'une relation acteur-épisode non prouvée ;
- recherche des anciens mots de passe dans le code publiable ;
- analyse Ruff et compilation Python ;
- contrôle HTTP local de la page D3 et de son `graph.json` (647 nœuds, 820 relations).

## Limites à expliquer en entretien

- les données d'acquisition sont des snapshots et le scraper initial n'est pas disponible ;
- la période créditée permet de relier un personnage à une saison, pas à un épisode précis ;
- les 95 pathologies sont des données narratives, pas un référentiel médical validé ;
- les nombres d'épisodes crédités viennent de la source et ne sont pas recalculables sans crédits
  détaillés ;
- le chargeur Neo4j est validé statiquement mais nécessite une instance Neo4j pour un test réel ;
- la vue D3 a été ajoutée lors de la modernisation et ne doit pas être présentée comme une partie
  du livrable académique original.

## Formulation honnête en entretien

Il est possible de présenter la collecte des snapshots, le nettoyage, la modélisation et les
premiers imports Neo4j comme le travail académique. Le schéma SQL exécutable, le chargeur
idempotent et l'interface D3 sont une remise en forme postérieure assistée par IA.
