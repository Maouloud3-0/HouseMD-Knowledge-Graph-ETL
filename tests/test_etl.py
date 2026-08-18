import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from housemd_etl import (  # noqa: E402, I001
    build_graph,
    build_model,
    read_sources,
    run_pipeline,
)


ROOT = Path(__file__).resolve().parents[1]


class HouseMDETLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sources = read_sources(ROOT / "data" / "raw")
        cls.model = build_model(cls.sources)
        cls.graph = build_graph(cls.model)

    def test_source_counts_and_episode_foreign_keys(self) -> None:
        self.assertEqual(len(self.model.seasons), 8)
        self.assertEqual(len(self.model.episodes), 178)
        self.assertEqual(len(self.model.characters), 174)
        self.assertEqual(len(self.model.medical_staff), 21)
        self.assertEqual((self.model.characters.role == "doctor").sum(), 21)
        self.assertTrue(set(self.model.episodes.season_id).issubset(set(self.model.seasons.season_id)))

    def test_every_graph_relationship_resolves(self) -> None:
        node_ids = {node["id"] for node in self.graph["nodes"]}
        self.assertTrue(self.graph["links"])
        self.assertTrue(
            all(
                link["source"] in node_ids and link["target"] in node_ids
                for link in self.graph["links"]
            )
        )

    def test_graph_does_not_claim_exact_episode_appearances(self) -> None:
        relationship_types = {link["type"] for link in self.graph["links"]}
        self.assertNotIn("APPEARS_IN", relationship_types)
        self.assertNotIn("JOUER", relationship_types)
        self.assertIn("ACTIVE_DURING", relationship_types)

    def test_pipeline_creates_valid_sqlite_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory) / "reports"
            web = Path(temporary_directory) / "web"
            summary = run_pipeline(
                ROOT / "data" / "raw",
                output,
                ROOT / "sql" / "schema.sql",
                web,
            )
            connection = sqlite3.connect(output / "housemd.sqlite")
            try:
                violations = connection.execute("PRAGMA foreign_key_check").fetchall()
                episode_count = connection.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
            finally:
                connection.close()
            graph = json.loads((output / "graph.json").read_text(encoding="utf-8"))
            self.assertFalse(violations)
            self.assertEqual(episode_count, 178)
            self.assertEqual(summary["relational_rows"]["seasons"], 8)
            self.assertEqual(graph, json.loads((web / "graph.json").read_text(encoding="utf-8")))

    def test_public_sources_contain_no_original_passwords(self) -> None:
        source_text = "\n".join(
            path.read_text(encoding="utf-8")
            for folder in (ROOT / "src", ROOT / "cypher")
            for path in folder.glob("**/*")
            if path.suffix in {".py", ".cypher"}
        ).lower()
        for hardcoded_pattern in ('pwd="', 'password = "', 'auth=("'):
            self.assertNotIn(hardcoded_pattern, source_text)


if __name__ == "__main__":
    unittest.main()
