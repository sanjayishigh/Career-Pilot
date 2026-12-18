from typing import Union

from app.core.config import settings
from app.core.logging import logger
from app.db.sqlite_repo import SQLiteRepository
from app.db.supabase_repo import SupabaseRepository

Repository = Union[SupabaseRepository, SQLiteRepository]

_repo_instance: Repository | None = None


def get_repository() -> Repository:
    global _repo_instance
    if _repo_instance is None:
        backend = settings.active_storage_backend
        if backend == "supabase":
            logger.info("Initialized SupabaseRepository (%s)", settings.SUPABASE_URL)
            _repo_instance = SupabaseRepository()
        else:
            logger.info("Initialized SQLiteRepository (%s)", settings.SQLITE_DB_PATH)
            _repo_instance = SQLiteRepository()
    return _repo_instance


def reset_repository_for_tests(repo: Repository | None) -> None:
    global _repo_instance
    _repo_instance = repo
