"""Safe, non-destructive helper to migrate local SQLite market cache & public AI snapshots to Supabase.

Reads backend/data/trademind.db in read-only mode and never deletes SQLite data.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.database.supabase_repo import SupabaseRepository


def main() -> None:
    if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
        raise SystemExit(
            "Set SUPABASE_URL and SUPABASE_SECRET_KEY before running this migration script."
        )
    db_path = settings.SQLITE_DB_PATH
    if not db_path.exists():
        print(f"No local SQLite DB found at {db_path}. Nothing to migrate.")
        return

    supa = SupabaseRepository()
    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        cache_rows = conn.execute("SELECT * FROM market_cache").fetchall()
        for row in cache_rows:
            supa.save_cached_ohlcv(
                row["symbol"], row["payload_json"], row["meta_json"], row["fetched_at"]
            )
        print(f"Migrated {len(cache_rows)} market_cache entries.")

        ai_rows = conn.execute(
            "SELECT * FROM ai_predictions WHERE user_id IS NULL"
        ).fetchall()
        for row in ai_rows:
            supa.save_ai_prediction(
                {
                    "symbol": row["symbol"],
                    "signal": row["signal"],
                    "predicted_direction": row["predicted_direction"],
                    "confidence": row["confidence"],
                    "prob_up": row["prob_up"],
                    "prob_down": row["prob_down"],
                    "horizon_days": row["horizon_days"],
                    "latest_close": row["latest_close"],
                    "as_of_date": row["as_of_date"],
                    "reasons": json.loads(row["reasons_json"]),
                    "indicators": json.loads(row["indicators_json"]),
                    "data_source": row["data_source"],
                    "freshness_status": row["freshness_status"],
                },
                user_id=None,
            )
        print(f"Migrated {len(ai_rows)} public ai_predictions entries.")
        print("Local SQLite database was preserved intact (read-only).")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
