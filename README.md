# HouseMD Knowledge Graph ETL

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Neo4j](https://img.shields.io/badge/Neo4j-knowledge%20graph-4581C3?logo=neo4j&logoColor=white)](https://neo4j.com/)
[![D3.js](https://img.shields.io/badge/D3.js-visualization-F9A03C?logo=d3dotjs&logoColor=white)](https://d3js.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Pipeline ETL Python modélisant les saisons, épisodes, acteurs, personnages et cas médicaux de
la série *House M.D.* dans une base SQL et un graphe Neo4j, avec une visualisation D3.

Projet initialement réalisé dans le cadre de la SAÉ 5.02 du BUT Science des Données.

![Résultat Neo4j du projet académique](docs/images/original-neo4j-graph.png)

## Données modélisées

- **8 saisons** et **178 épisodes** ;
- **174 personnages** et **173 interprètes identifiés** ;
- **21 membres du personnel médical** et leurs spécialités ;
- **95 patients** et 94 pathologies narratives distinctes ;
- **58 autres personnages** participant aux intrigues ;
- graphe généré de **647 nœuds** et **820 relations** ;
- périodes d'activité par saison, sans inventer de crédits épisode par épisode.

## Architecture

```text
HouseMD-Knowledge-Graph-ETL/
├── data/raw/                  # Six snapshots CSV canoniques
├── sql/schema.sql             # Schéma relationnel normalisé
├── cypher/constraints.cypher  # Contraintes Neo4j
├── src/
│   ├── housemd_etl.py         # CSV -> SQLite + JSON
│   └── neo4j_loader.py        # JSON -> Neo4j
├── web/
│   ├── index.html             # Visualisation D3
│   └── graph.json             # Graphe généré
├── reports/                   # Base SQLite, graphe et résumé
├── tests/test_etl.py
└── docs/                      # Modèle et rapport des corrections
```

## Installation

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Générer la base et le graphe

```powershell
python src/housemd_etl.py
```

Cette commande produit `reports/housemd.sqlite`, `reports/graph.json`,
`reports/summary.json` et actualise `web/graph.json`.

Exemple de requête SQL :

```sql
SELECT s.name, COUNT(e.episode_id) AS episode_count
FROM seasons AS s
JOIN episodes AS e USING (season_id)
GROUP BY s.season_id, s.name
ORDER BY s.season_id;
```

## Charger Neo4j

Copier `.env.example` vers `.env`, puis définir un mot de passe local. Les variables doivent
être chargées dans le terminal avant l'exécution :

```powershell
$env:NEO4J_PASSWORD = "votre_mot_de_passe_local"
python src/neo4j_loader.py
```

Le chargeur utilise des paramètres, des lots `UNWIND`, des contraintes d'unicité et `MERGE`.
Il peut donc être relancé sans créer volontairement de doublons.

## Visualiser avec D3

```powershell
python -m http.server 8000 -d web
```

Ouvrir ensuite `http://localhost:8000`. La page propose trois vues : épisodes/saisons,
distribution et périodes du casting, puis rôles médicaux et pathologies.

## Sémantique importante

Les sources indiquent une période créditée et un nombre total d'épisodes par acteur, mais pas
la liste exacte de leurs épisodes. Le graphe utilise donc `ACTIVE_DURING` entre personnage et
saison avec la propriété `basis="credited_year_range"`. Il ne crée pas une relation
`APPEARS_IN` non démontrable.

Le [modèle de données](docs/DATA_MODEL.md) décrit les relations. Le
[rapport de modernisation](docs/MODERNIZATION_REPORT.md) documente chaque correction, son
motif et les limites à présenter en entretien.

## Vérification locale

```powershell
python -m unittest -v tests/test_etl.py
ruff check src tests
python -m compileall -q src tests
```

## Limite d'acquisition

Le dossier académique disponible ne contient pas le scraper initial. Ce dépôt rend donc
reproductibles le nettoyage, la modélisation, le stockage et la visualisation à partir des
snapshots CSV, sans prétendre automatiser de nouveau leur collecte.

## Licence

Le code est distribué sous licence [MIT](LICENSE). Les données restent un snapshot pédagogique
du projet universitaire.
