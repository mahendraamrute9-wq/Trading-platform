"""Database repository factory (SQLite default, ready for Supabase)."""

from __future__ import annotations

from app.config import settings
from app.database.base import DatabaseRepository
from app.database.sqlite_repo import SQLiteRepository


def get_repository() -> DatabaseRepository:
    if settings.DATABASE_BACKEND == "supabase":
        raise NotImplementedError(
            "Supabase repository adapter can be plugged into DatabaseRepository here."
        )
    return SQLiteRepository()


repo: DatabaseRepository = get_repository()
