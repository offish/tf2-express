# Copyright (c) 2026-2027 offish

from express.databases.mongodb import MongoDB
from express.databases.sqlite import SQLite

type DatabaseProvider = MongoDB | SQLite
DATABASE_PROVIDERS: DatabaseProvider = [MongoDB, SQLite]


def get_database_provider(provider: str, username: str) -> DatabaseProvider:
    for i in DATABASE_PROVIDERS:
        if provider.lower() == i.__name__.lower():
            return i(username)

    msg = f"Unknown provider: {provider}"
    raise ValueError(msg)


__all__ = ["DATABASE_PROVIDERS", "DatabaseProvider", "get_database_provider"]
