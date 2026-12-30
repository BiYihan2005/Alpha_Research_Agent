CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    parent_run_id TEXT,
    created_at TEXT NOT NULL,
    question TEXT NOT NULL,
    dataset_fp TEXT NOT NULL,
    horizon INTEGER NOT NULL,
    status TEXT NOT NULL,
    record_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS experiments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(run_id),
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    formula TEXT NOT NULL,
    canonical TEXT,              -- NULL when the formula is illegal
    cache_key TEXT,              -- formula + data + protocol + direction + engine
    dataset_fp TEXT NOT NULL,
    horizon INTEGER NOT NULL,
    direction INTEGER NOT NULL,
    status TEXT NOT NULL,        -- passed / failed / insufficient / illegal / compute_failed / control
    measured INTEGER NOT NULL,   -- 1 when statistics were actually looked at
    opened_out_sample INTEGER NOT NULL,
    reused_from INTEGER,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_experiments_key ON experiments(cache_key);
CREATE INDEX IF NOT EXISTS idx_experiments_data ON experiments(dataset_fp, horizon);
