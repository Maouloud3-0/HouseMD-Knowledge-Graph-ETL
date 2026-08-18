"""Load the generated House M.D. graph bundle into Neo4j."""

from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase

NODE_QUERIES = {
    label: f"UNWIND $rows AS row MERGE (n:{label} {{node_id: row.id}}) SET n += row.properties"
    for label in ("Season", "Episode", "Actor", "Character", "Condition", "Specialty")
}

RELATIONSHIP_QUERIES = {
    ("Episode", "IN_SEASON", "Season"): (
        "UNWIND $rows AS row "
        "MATCH (a:Episode {node_id: row.source}) MATCH (b:Season {node_id: row.target}) "
        "MERGE (a)-[r:IN_SEASON]->(b) SET r += row.properties"
    ),
    ("Actor", "PORTRAYS", "Character"): (
        "UNWIND $rows AS row "
        "MATCH (a:Actor {node_id: row.source}) MATCH (b:Character {node_id: row.target}) "
        "MERGE (a)-[r:PORTRAYS]->(b) SET r += row.properties"
    ),
    ("Character", "ACTIVE_DURING", "Season"): (
        "UNWIND $rows AS row "
        "MATCH (a:Character {node_id: row.source}) MATCH (b:Season {node_id: row.target}) "
        "MERGE (a)-[r:ACTIVE_DURING]->(b) SET r += row.properties"
    ),
    ("Character", "DIAGNOSED_WITH", "Condition"): (
        "UNWIND $rows AS row "
        "MATCH (a:Character {node_id: row.source}) MATCH (b:Condition {node_id: row.target}) "
        "MERGE (a)-[r:DIAGNOSED_WITH]->(b) SET r += row.properties"
    ),
    ("Character", "HAS_SPECIALTY", "Specialty"): (
        "UNWIND $rows AS row "
        "MATCH (a:Character {node_id: row.source}) MATCH (b:Specialty {node_id: row.target}) "
        "MERGE (a)-[r:HAS_SPECIALTY]->(b) SET r += row.properties"
    ),
}


def read_graph(path: Path) -> dict[str, list[dict[str, Any]]]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_graph(graph_path: Path, constraints_path: Path) -> dict[str, int]:
    uri = os.getenv("NEO4J_URI", "neo4j://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD")
    database = os.getenv("NEO4J_DATABASE", "neo4j")
    if not password:
        raise SystemExit("NEO4J_PASSWORD must be defined in the environment.")

    graph = read_graph(graph_path)
    nodes_by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for node in graph["nodes"]:
        nodes_by_type[node["type"]].append(node)

    links_by_type: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for link in graph["links"]:
        key = (link["source_type"], link["type"], link["target_type"])
        links_by_type[key].append(link)

    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        driver.verify_connectivity()
        statements = [
            part.strip()
            for part in constraints_path.read_text(encoding="utf-8").split(";")
            if part.strip()
        ]
        for statement in statements:
            driver.execute_query(statement, database_=database)
        for node_type, rows in nodes_by_type.items():
            driver.execute_query(
                NODE_QUERIES[node_type], parameters_={"rows": rows}, database_=database
            )
        for relation_key, rows in links_by_type.items():
            query = RELATIONSHIP_QUERIES.get(relation_key)
            if query is None:
                raise ValueError(f"Unsupported relationship shape: {relation_key}")
            driver.execute_query(query, parameters_={"rows": rows}, database_=database)

    return {"nodes_loaded": len(graph["nodes"]), "relationships_loaded": len(graph["links"])}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, default=Path("reports/graph.json"))
    parser.add_argument("--constraints", type=Path, default=Path("cypher/constraints.cypher"))
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    print(json.dumps(load_graph(arguments.graph, arguments.constraints), indent=2))
