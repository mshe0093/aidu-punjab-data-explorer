-- ============================================================================
-- AIDU Punjab District Socio-Economic & Development Explorer (PROJ-01)
-- ASG-01: Normalized 3-Table Relational Schema
-- Compatible with SQLite 3 (local) and PostgreSQL 15+ (Week 8 Docker)
-- ============================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS observations;
DROP TABLE IF EXISTS indicators;
DROP TABLE IF EXISTS districts;

-- 1. Districts dimension table (36 Punjab Districts across 9 Divisions)
CREATE TABLE districts (
    district_id    INTEGER PRIMARY KEY,
    district_name  TEXT NOT NULL UNIQUE,
    division_name  TEXT NOT NULL
);

-- 2. Indicators metadata dimension table
CREATE TABLE indicators (
    indicator_id    INTEGER PRIMARY KEY,
    indicator_code  TEXT NOT NULL UNIQUE,
    indicator_name  TEXT NOT NULL,
    sector          TEXT NOT NULL CHECK (sector IN ('Education', 'Health', 'Demographics', 'Infrastructure')),
    unit            TEXT NOT NULL,
    source_dataset  TEXT NOT NULL,
    description     TEXT
);

-- 3. Observations fact table linking districts and indicators by year
CREATE TABLE observations (
    observation_id  INTEGER PRIMARY KEY,
    district_id     INTEGER NOT NULL,
    indicator_id    INTEGER NOT NULL,
    year            INTEGER NOT NULL CHECK (year BETWEEN 1990 AND 2030),
    value           REAL,
    data_note       TEXT,
    FOREIGN KEY (district_id)  REFERENCES districts(district_id)   ON DELETE RESTRICT,
    FOREIGN KEY (indicator_id) REFERENCES indicators(indicator_id) ON DELETE RESTRICT,
    UNIQUE (district_id, indicator_id, year)
);

-- Performance indexes for Week 3-4 FastAPI filter queries (district, division, sector, year)
CREATE INDEX idx_districts_division      ON districts(division_name);
CREATE INDEX idx_indicators_sector       ON indicators(sector);
CREATE INDEX idx_observations_district   ON observations(district_id);
CREATE INDEX idx_observations_indicator  ON observations(indicator_id);
CREATE INDEX idx_observations_year       ON observations(year);
