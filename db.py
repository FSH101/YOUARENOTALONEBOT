
"""Database helpers for YOUARENOTALONEBOT.

The functions in this module provide an asynchronous API for persisting
thoughts and messages of support.  All helpers ensure that foreign key
constraints are respected and expose small convenience features such as
returning the number of affected rows.  The database is stored in the
``thoughts.db`` file located in the project root.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional, Sequence

import aiosqlite

DB_PATH = "thoughts.db"


@asynccontextmanager
async def _get_connection() -> AsyncIterator[aiosqlite.Connection]:
    """Return a database connection with foreign keys enabled."""

    connection = await aiosqlite.connect(DB_PATH)
    try:
        await connection.execute("PRAGMA foreign_keys = ON;")
        yield connection
    finally:
        await connection.close()


async def init_db() -> None:
    """Create required tables if they are missing."""

    async with _get_connection() as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS thoughts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                topic TEXT,
                reply_to INTEGER,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS supports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thought_id INTEGER NOT NULL,
                supporter_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (thought_id) REFERENCES thoughts (id) ON DELETE CASCADE
            );
            """
        )
        await db.commit()


async def save_thought(
    user_id: int,
    text: str,
    topic: Optional[str] = None,
    reply_to: Optional[int] = None,
) -> int:
    """Persist a new thought and return its identifier."""

    async with _get_connection() as db:
        cursor = await db.execute(
            "INSERT INTO thoughts (user_id, text, topic, reply_to) VALUES (?, ?, ?, ?);",
            (user_id, text, topic, reply_to),
        )
        await db.commit()
        return cursor.lastrowid


async def get_random_thought(
    exclude_user_id: Optional[int] = None,
) -> Optional[tuple[int, str]]:
    """Return a random thought, optionally skipping a user."""

    query = "SELECT id, text FROM thoughts"
    params: Sequence[object] = ()
    if exclude_user_id is not None:
        query += " WHERE user_id != ?"
        params = (exclude_user_id,)
    query += " ORDER BY RANDOM() LIMIT 1;"

    async with _get_connection() as db:
        async with db.execute(query, params) as cursor:
            row = await cursor.fetchone()
            return (row[0], row[1]) if row else None


async def get_thought_author(thought_id: int) -> Optional[int]:
    """Return the user id of the thought author or ``None``."""

    async with _get_connection() as db:
        async with db.execute(
            "SELECT user_id FROM thoughts WHERE id = ?;",
            (thought_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None


async def save_support(thought_id: int, supporter_id: int, text: str) -> int:
    """Persist a message of support and return its identifier."""

    async with _get_connection() as db:
        cursor = await db.execute(
            "INSERT INTO supports (thought_id, supporter_id, text) VALUES (?, ?, ?);",
            (thought_id, supporter_id, text),
        )
        await db.commit()
        return cursor.lastrowid


async def count_supports(thought_id: int) -> int:
    """Return how many supports a thought has received."""

    async with _get_connection() as db:
        async with db.execute(
            "SELECT COUNT(*) FROM supports WHERE thought_id = ?;",
            (thought_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0


async def get_user_thoughts(user_id: int, sort_by: str = "date_desc") -> list[tuple[int, str, Optional[str], str]]:
    """Fetch thoughts created by a user sorted by the requested column."""

    query = "SELECT id, text, topic, created_at FROM thoughts WHERE user_id = ?"
    if sort_by == "date_asc":
        query += " ORDER BY created_at ASC"
    elif sort_by == "topic":
        query += " ORDER BY topic ASC, created_at DESC"
    else:
        query += " ORDER BY created_at DESC"

    async with _get_connection() as db:
        async with db.execute(query, (user_id,)) as cursor:
            return await cursor.fetchall()


async def delete_thought(user_id: int, thought_id: int) -> bool:
    """Delete a thought owned by ``user_id``.  Returns ``True`` if removed."""

    async with _get_connection() as db:
        cursor = await db.execute(
            "DELETE FROM thoughts WHERE id = ? AND user_id = ?;",
            (thought_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0


async def get_support_replies(user_id: int) -> list[str]:
    """Return the latest support messages for the user's thoughts."""

    async with _get_connection() as db:
        async with db.execute(
            """
            SELECT s.text
            FROM thoughts t
            JOIN supports s ON s.thought_id = t.id
            WHERE t.user_id = ?
            ORDER BY s.created_at DESC;
            """,
            (user_id,),
        ) as cursor:
            return [row[0] async for row in cursor]
