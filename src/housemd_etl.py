"""Normalize House M.D. CSV snapshots into SQLite and graph JSON outputs."""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass
class HouseModel:
    seasons: pd.DataFrame
    episodes: pd.DataFrame
    actors: pd.DataFrame
    characters: pd.DataFrame
    portrayals: pd.DataFrame
    medical_staff: pd.DataFrame
    patients: pd.DataFrame
    participants: pd.DataFrame
    character_seasons: pd.DataFrame


SOURCE_FILES = {
    "seasons": "seasons.csv",
    "episodes": "episodes.csv",
    "actor_characters": "actor_characters.csv",
    "medical_staff": "medical_staff.csv",
    "patients": "patients.csv",
    "participants": "participants.csv",
}

REQUIRED_COLUMNS = {
    "seasons": {"Num_Season", "Season", "Description", "EpisodeDescription"},
    "episodes": {"num_episode", "nom_episode", "resume", "num_saison", "annee_sortie"},
    "actor_characters": {
        "num_personnage",
        "prenom_personnage",
        "role",
        "prenom_acteur",
        "nom_acteur",
    },
    "medical_staff": {"num_personnagem", "Spécialité"},
    "patients": {"num_personnagepa", "Maladie"},
    "participants": {"num_personnagepar", "name"},
}


def read_sources(input_dir: Path) -> dict[str, pd.DataFrame]:
    """Read the six canonical CSV snapshots and validate their schemas."""
    sources: dict[str, pd.DataFrame] = {}
    for key, filename in SOURCE_FILES.items():
        path = input_dir / filename
        frame = pd.read_csv(path, sep=None, engine="python", encoding="utf-8-sig")
        missing = REQUIRED_COLUMNS[key].difference(frame.columns)
        if missing:
            names = ", ".join(sorted(missing))
            raise ValueError(f"{filename} is missing required columns: {names}")
        sources[key] = frame
    return sources


def clean_text(value: Any) -> str | None:
    """Return a trimmed string or None for empty spreadsheet values."""
    if pd.isna(value):
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def optional_int(value: Any) -> int | None:
    """Convert spreadsheet numbers to integers while preserving missing values."""
    number = pd.to_numeric(value, errors="coerce")
    return None if pd.isna(number) else int(number)


def extract_episode_count(value: Any) -> int | None:
    text = clean_text(value)
    if text is None:
        return None
    match = re.search(r"\d+", text)
    return int(match.group()) if match else None


def extract_year_range(row: pd.Series) -> tuple[int | None, int | None]:
    """Recover credited years without inventing an episode-level appearance."""
    start = optional_int(row.get("annee_debut"))
    end = optional_int(row.get("annee_fin"))
    years = [int(value) for value in re.findall(r"\d{4}", clean_text(row.get("annee")) or "")]
    if start is None and years:
        start = years[0]
    if end is None and len(years) > 1:
        end = years[-1]
    if start is not None and end is None:
        end = start
    return start, end


def grouped_text(frame: pd.DataFrame, id_column: str, value_column: str) -> pd.DataFrame:
    """Collapse repeated identifiers into one semicolon-separated text value."""
    rows = []
    for identifier, group in frame.groupby(id_column, dropna=True):
        values = sorted({text for value in group[value_column] if (text := clean_text(value))})
        rows.append((int(identifier), "; ".join(values) or None))
    return pd.DataFrame(rows, columns=["character_id", value_column])


def normalize_medical_staff(
    raw_medical_staff: pd.DataFrame,
    characters: pd.DataFrame,
) -> pd.DataFrame:
    """Repair medical IDs by matching the authoritative character names when possible."""
    character_lookup = {
        (
            (row.first_name or "").casefold(),
            (row.last_name or "").casefold(),
        ): int(row.character_id)
        for row in characters.itertuples(index=False)
    }
    repaired_rows = []
    for row in raw_medical_staff.itertuples(index=False):
        name_key = (
            (clean_text(row.prenom_personnage) or "").casefold(),
            (clean_text(row.nom_personnage) or "").casefold(),
        )
        source_id = optional_int(row.num_personnagem)
        character_id = character_lookup.get(name_key, source_id)
        if character_id is not None:
            repaired_rows.append((character_id, clean_text(row.Spécialité)))
    repaired = pd.DataFrame(repaired_rows, columns=["character_id", "specialty"])
    return grouped_text(repaired, "character_id", "specialty")


def build_model(sources: dict[str, pd.DataFrame]) -> HouseModel:
    """Normalize source tables and derive only relationships supported by the snapshots."""
    raw_seasons = sources["seasons"]
    seasons = pd.DataFrame(
        {
            "season_id": pd.to_numeric(raw_seasons["Num_Season"]).astype(int),
            "name": raw_seasons["Season"].map(clean_text),
            "description": raw_seasons["Description"].map(clean_text),
            "featured_reference": raw_seasons["EpisodeDescription"].map(clean_text),
            "audience_millions": pd.to_numeric(
                raw_seasons.get("audiance_in_millions"), errors="coerce"
            ),
            "average_episode_duration": pd.to_numeric(
                raw_seasons.get("avgdurEpisodes"), errors="coerce"
            ).astype("Int64"),
        }
    )

    raw_episodes = sources["episodes"]
    episodes = pd.DataFrame(
        {
            "episode_id": pd.to_numeric(raw_episodes["num_episode"]).astype(int),
            "title": raw_episodes["nom_episode"].map(clean_text),
            "summary": raw_episodes["resume"].map(clean_text),
            "season_id": pd.to_numeric(raw_episodes["num_saison"]).astype(int),
            "release_year": pd.to_numeric(raw_episodes["annee_sortie"], errors="coerce").astype(
                "Int64"
            ),
        }
    )

    raw_cast = sources["actor_characters"].copy()
    cast_ids = pd.to_numeric(raw_cast["num_personnage"]).astype(int)
    doctor_ids = set(
        pd.to_numeric(sources["medical_staff"]["num_personnagem"], errors="coerce")
        .dropna()
        .astype(int)
    )
    patient_ids = set(
        pd.to_numeric(sources["patients"]["num_personnagepa"], errors="coerce")
        .dropna()
        .astype(int)
    )
    participant_ids = set(
        pd.to_numeric(sources["participants"]["num_personnagepar"], errors="coerce")
        .dropna()
        .astype(int)
    )

    roles = []
    for identifier, source_role in zip(cast_ids, raw_cast["role"], strict=True):
        if identifier in doctor_ids:
            roles.append("doctor")
        elif identifier in patient_ids:
            roles.append("patient")
        elif identifier in participant_ids:
            roles.append("participant")
        else:
            normalized_role = (clean_text(source_role) or "unknown").lower()
            roles.append({"medecin": "doctor", "participe": "participant"}.get(
                normalized_role, normalized_role
            ))

    characters = pd.DataFrame(
        {
            "character_id": cast_ids,
            "first_name": raw_cast["prenom_personnage"].map(clean_text),
            "last_name": raw_cast.get("nom_personnage", pd.Series(dtype=object)).map(clean_text),
            "role": roles,
        }
    )

    year_ranges = raw_cast.apply(extract_year_range, axis=1)
    actors = pd.DataFrame(
        {
            "actor_id": cast_ids,
            "first_name": raw_cast["prenom_acteur"].map(clean_text),
            "last_name": raw_cast["nom_acteur"].map(clean_text),
            "credited_episode_count": raw_cast.get("nb_episode", pd.Series(dtype=object)).map(
                extract_episode_count
            ),
            "start_year": [item[0] for item in year_ranges],
            "end_year": [item[1] for item in year_ranges],
        }
    ).dropna(subset=["first_name", "last_name"], how="all")

    portrayals = pd.DataFrame(
        {
            "actor_id": actors["actor_id"].astype(int),
            "character_id": actors["actor_id"].astype(int),
        }
    )

    medical_staff = normalize_medical_staff(sources["medical_staff"], characters)
    patients = grouped_text(sources["patients"], "num_personnagepa", "Maladie").rename(
        columns={"Maladie": "condition_name"}
    )
    participants = grouped_text(
        sources["participants"], "num_personnagepar", "name"
    ).rename(columns={"name": "display_name"})

    season_years = episodes.groupby("season_id")["release_year"].agg(["min", "max"])
    active_rows: list[tuple[int, int, str]] = []
    for row in actors.itertuples(index=False):
        if row.start_year is None or row.end_year is None:
            continue
        for season_id, season_row in season_years.iterrows():
            if row.start_year <= int(season_row["max"]) and row.end_year >= int(
                season_row["min"]
            ):
                active_rows.append((row.actor_id, int(season_id), "credited_year_range"))
    character_seasons = pd.DataFrame(
        active_rows,
        columns=["character_id", "season_id", "relation_basis"],
    ).drop_duplicates()

    return HouseModel(
        seasons=seasons,
        episodes=episodes,
        actors=actors,
        characters=characters,
        portrayals=portrayals,
        medical_staff=medical_staff,
        patients=patients,
        participants=participants,
        character_seasons=character_seasons,
    )


def sql_value(value: Any) -> Any:
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def frame_rows(frame: pd.DataFrame) -> list[tuple[Any, ...]]:
    return [tuple(sql_value(value) for value in row) for row in frame.itertuples(index=False)]


def write_sqlite(model: HouseModel, schema_path: Path, output_path: Path) -> None:
    """Build the relational database atomically and validate its foreign keys."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(".tmp")
    temporary_path.unlink(missing_ok=True)
    connection = sqlite3.connect(temporary_path)
    try:
        connection.executescript(schema_path.read_text(encoding="utf-8"))
        for table_name in (
            "seasons",
            "episodes",
            "actors",
            "characters",
            "portrayals",
            "medical_staff",
            "patients",
            "participants",
            "character_seasons",
        ):
            frame = getattr(model, table_name)
            placeholders = ", ".join("?" for _ in frame.columns)
            columns = ", ".join(frame.columns)
            connection.executemany(
                f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})",
                frame_rows(frame),
            )
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise ValueError(f"SQLite foreign-key violations: {violations}")
        connection.commit()
    finally:
        connection.close()
    temporary_path.replace(output_path)


def json_properties(row: Any, excluded: set[str]) -> dict[str, Any]:
    properties = {}
    for key, value in row._asdict().items():
        if key not in excluded and not pd.isna(value):
            properties[key] = value.item() if hasattr(value, "item") else value
    return properties


def build_graph(model: HouseModel) -> dict[str, list[dict[str, Any]]]:
    """Create a portable property-graph bundle shared by Neo4j and D3."""
    nodes: list[dict[str, Any]] = []
    links: list[dict[str, Any]] = []

    node_specs = [
        ("Season", model.seasons, "season_id", "season"),
        ("Episode", model.episodes, "episode_id", "episode"),
        ("Actor", model.actors, "actor_id", "actor"),
        ("Character", model.characters, "character_id", "character"),
    ]
    for node_type, frame, key, prefix in node_specs:
        for row in frame.itertuples(index=False):
            identifier = getattr(row, key)
            properties = json_properties(row, {key})
            nodes.append(
                {
                    "id": f"{prefix}:{identifier}",
                    "type": node_type,
                    "properties": properties,
                }
            )

    condition_names = sorted(model.patients["condition_name"].dropna().unique())
    condition_ids = {name: f"condition:{index}" for index, name in enumerate(condition_names, 1)}
    for name, identifier in condition_ids.items():
        nodes.append({"id": identifier, "type": "Condition", "properties": {"name": name}})

    specialty_names = sorted(model.medical_staff["specialty"].dropna().unique())
    specialty_ids = {name: f"specialty:{index}" for index, name in enumerate(specialty_names, 1)}
    for name, identifier in specialty_ids.items():
        nodes.append({"id": identifier, "type": "Specialty", "properties": {"name": name}})

    for row in model.episodes.itertuples(index=False):
        links.append(
            {
                "source": f"episode:{row.episode_id}",
                "source_type": "Episode",
                "target": f"season:{row.season_id}",
                "target_type": "Season",
                "type": "IN_SEASON",
                "properties": {},
            }
        )
    for row in model.portrayals.itertuples(index=False):
        links.append(
            {
                "source": f"actor:{row.actor_id}",
                "source_type": "Actor",
                "target": f"character:{row.character_id}",
                "target_type": "Character",
                "type": "PORTRAYS",
                "properties": {},
            }
        )
    for row in model.character_seasons.itertuples(index=False):
        links.append(
            {
                "source": f"character:{row.character_id}",
                "source_type": "Character",
                "target": f"season:{row.season_id}",
                "target_type": "Season",
                "type": "ACTIVE_DURING",
                "properties": {"basis": row.relation_basis},
            }
        )
    for row in model.patients.itertuples(index=False):
        if row.condition_name:
            links.append(
                {
                    "source": f"character:{row.character_id}",
                    "source_type": "Character",
                    "target": condition_ids[row.condition_name],
                    "target_type": "Condition",
                    "type": "DIAGNOSED_WITH",
                    "properties": {},
                }
            )
    for row in model.medical_staff.itertuples(index=False):
        if row.specialty:
            links.append(
                {
                    "source": f"character:{row.character_id}",
                    "source_type": "Character",
                    "target": specialty_ids[row.specialty],
                    "target_type": "Specialty",
                    "type": "HAS_SPECIALTY",
                    "properties": {},
                }
            )

    node_ids = {node["id"] for node in nodes}
    dangling = [
        link
        for link in links
        if link["source"] not in node_ids or link["target"] not in node_ids
    ]
    if dangling:
        raise ValueError(f"Graph contains {len(dangling)} dangling relationships.")
    return {"nodes": nodes, "links": links}


def count_by(items: list[dict[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        value = str(item[key])
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def run_pipeline(
    input_dir: Path,
    output_dir: Path,
    schema_path: Path,
    web_dir: Path,
) -> dict[str, Any]:
    sources = read_sources(input_dir)
    model = build_model(sources)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_sqlite(model, schema_path, output_dir / "housemd.sqlite")
    graph = build_graph(model)
    graph_text = json.dumps(graph, ensure_ascii=False, indent=2)
    (output_dir / "graph.json").write_text(graph_text, encoding="utf-8")
    web_dir.mkdir(parents=True, exist_ok=True)
    (web_dir / "graph.json").write_text(graph_text, encoding="utf-8")

    summary = {
        "relational_rows": {
            name: int(len(getattr(model, name)))
            for name in (
                "seasons",
                "episodes",
                "actors",
                "characters",
                "portrayals",
                "medical_staff",
                "patients",
                "participants",
                "character_seasons",
            )
        },
        "graph_nodes": count_by(graph["nodes"], "type"),
        "graph_relationships": count_by(graph["links"], "type"),
        "modeling_note": (
            "ACTIVE_DURING is inferred from credited year ranges; no exact actor-to-episode "
            "appearance is claimed."
        ),
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/raw"))
    parser.add_argument("--output", type=Path, default=Path("reports"))
    parser.add_argument("--schema", type=Path, default=Path("sql/schema.sql"))
    parser.add_argument("--web", type=Path, default=Path("web"))
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    result = run_pipeline(arguments.input, arguments.output, arguments.schema, arguments.web)
    print(json.dumps(result, ensure_ascii=False, indent=2))
