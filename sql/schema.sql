PRAGMA foreign_keys = ON;

CREATE TABLE seasons (
    season_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    featured_reference TEXT,
    audience_millions REAL,
    average_episode_duration INTEGER
);

CREATE TABLE episodes (
    episode_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    summary TEXT,
    season_id INTEGER NOT NULL REFERENCES seasons(season_id),
    release_year INTEGER
);

CREATE TABLE actors (
    actor_id INTEGER PRIMARY KEY,
    first_name TEXT,
    last_name TEXT,
    credited_episode_count INTEGER,
    start_year INTEGER,
    end_year INTEGER
);

CREATE TABLE characters (
    character_id INTEGER PRIMARY KEY,
    first_name TEXT NOT NULL,
    last_name TEXT,
    role TEXT NOT NULL
);

CREATE TABLE portrayals (
    actor_id INTEGER NOT NULL REFERENCES actors(actor_id),
    character_id INTEGER NOT NULL REFERENCES characters(character_id),
    PRIMARY KEY (actor_id, character_id)
);

CREATE TABLE medical_staff (
    character_id INTEGER PRIMARY KEY REFERENCES characters(character_id),
    specialty TEXT
);

CREATE TABLE patients (
    character_id INTEGER PRIMARY KEY REFERENCES characters(character_id),
    condition_name TEXT
);

CREATE TABLE participants (
    character_id INTEGER PRIMARY KEY REFERENCES characters(character_id),
    display_name TEXT
);

CREATE TABLE character_seasons (
    character_id INTEGER NOT NULL REFERENCES characters(character_id),
    season_id INTEGER NOT NULL REFERENCES seasons(season_id),
    relation_basis TEXT NOT NULL,
    PRIMARY KEY (character_id, season_id)
);

CREATE INDEX idx_episodes_season ON episodes(season_id);
CREATE INDEX idx_characters_role ON characters(role);
CREATE INDEX idx_character_seasons_season ON character_seasons(season_id);
