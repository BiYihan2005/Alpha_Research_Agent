CREATE TABLE IF NOT EXISTS factors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    formula TEXT,
    hypothesis TEXT,
    logic TEXT,
    status TEXT,
    mean_rank_ic REAL,
    icir REAL,
    turnover REAL,
    max_corr_with_existing REAL,
    complexity_score REAL,
    final_score REAL,
    metrics_json TEXT,
    created_at TEXT
);
