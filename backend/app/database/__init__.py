"""Database repository factory (SQLite default; Supabase PostgREST when configured)."""

from __future__ import annotations

from app.config import settings
from app.database.base import DatabaseRepository
from app.database.sqlite_repo import SQLiteRepository
from app.database.supabase_repo import SupabaseRepository


def get_repository() -> DatabaseRepository:
    if settings.DATABASE_BACKEND == "supabase":
        if not settings.SUPABASE_URL or not (
            settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_ANON_KEY
        ):
            raise RuntimeError(
                "DATABASE_BACKEND=supabase requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY."
            )
        return SupabaseRepository()
    return SQLiteRepository()


repo: DatabaseRepository = get_repository()
