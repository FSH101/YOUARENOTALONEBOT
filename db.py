from __future__ import annotations

import os
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import aiosqlite


DEFAULT_DB_PATH = Path(os.getenv("THOUGHTS_DB", "thoughts.db"))


@dataclass(slots=True)
class Thought:
    id: int
    user_id: int
    text: str
    topic: Optional[str]
    created_at: str


@dataclass(slots=True)
class Support:
    id: int
    thought_id: int
    supporter_id: int
    text: str
    created_at: str


async def init_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Create tables and indexes if they are missing."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(path) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        await db.execute("PRAGMA journal_mode = WAL;")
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
        await db.execute(
            """CREATE INDEX IF NOT EXISTS idx_thoughts_user ON thoughts(user_id);"""
        )
        await db.execute(
            """CREATE INDEX IF NOT EXISTS idx_supports_thought ON supports(thought_id);"""
        )
        await db.commit()


async def add_thought(
    user_id: int,
    text: str,
    topic: Optional[str] = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        cursor = await db.execute(
            "INSERT INTO thoughts (user_id, text, topic) VALUES (?, ?, ?);",
            (user_id, text, topic),
        )
        await db.commit()
        return cursor.lastrowid


async def list_user_thoughts(
    user_id: int,
    sort: str = "date_desc",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[Thought]:
    ordering = {
        "date_desc": "created_at DESC",
        "date_asc": "created_at ASC",
        "topic": "COALESCE(topic, '\uFFFF') ASC, created_at DESC",
    }.get(sort, "created_at DESC")

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON;")
        async with db.execute(
            f"SELECT id, user_id, text, topic, created_at FROM thoughts WHERE user_id = ? ORDER BY {ordering};",
            (user_id,),
        ) as cursor:
            rows = await cursor.fetchall()
            return [
                Thought(
                    id=row["id"],
                    user_id=row["user_id"],
                    text=row["text"],
                    topic=row["topic"],
                    created_at=row["created_at"],
                )
                for row in rows
            ]


async def remove_thought(
    user_id: int,
    thought_id: int,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        cursor = await db.execute(
            "DELETE FROM thoughts WHERE id = ? AND user_id = ?;",
            (thought_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0


async def fetch_thought_author(
    thought_id: int,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Optional[int]:
    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        async with db.execute(
            "SELECT user_id FROM thoughts WHERE id = ?;", (thought_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None


async def count_supports(
    thought_id: int,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        async with db.execute(
            "SELECT COUNT(*) FROM supports WHERE thought_id = ?;",
            (thought_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0


async def add_support(
    thought_id: int,
    supporter_id: int,
    text: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        cursor = await db.execute(
            "INSERT INTO supports (thought_id, supporter_id, text) VALUES (?, ?, ?);",
            (thought_id, supporter_id, text),
        )
        await db.commit()
        return cursor.lastrowid


async def fetch_support_messages_for_author(
    user_id: int,
    limit: int = 10,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[Support]:
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON;")
        async with db.execute(
            """
            SELECT s.id, s.thought_id, s.supporter_id, s.text, s.created_at
            FROM supports s
            JOIN thoughts t ON t.id = s.thought_id
            WHERE t.user_id = ?
            ORDER BY s.created_at DESC
            LIMIT ?;
            """,
            (user_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
            return [
                Support(
                    id=row["id"],
                    thought_id=row["thought_id"],
                    supporter_id=row["supporter_id"],
                    text=row["text"],
                    created_at=row["created_at"],
                )
                for row in rows
            ]


async def pick_random_thought(
    *,
    exclude_user_id: Optional[int] = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Optional[Thought]:
    base_query = "SELECT id, user_id, text, topic, created_at FROM thoughts"
    conditions: list[str] = []
    params: list[int] = []
    if exclude_user_id is not None:
        conditions.append("user_id != ?")
        params.append(exclude_user_id)

    if conditions:
        base_query += " WHERE " + " AND ".join(conditions)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON;")

        async with db.execute(
            f"SELECT COUNT(*) FROM ({base_query});", params
        ) as cursor:
            total_row = await cursor.fetchone()
            total = total_row[0] if total_row else 0
            if total == 0:
                return None

        offset = random.randint(0, total - 1)
        async with db.execute(
            f"{base_query} ORDER BY id LIMIT 1 OFFSET ?;",
            (*params, offset),
        ) as cursor:
            row = await cursor.fetchone()
            if row is None:
                return None
            return Thought(
                id=row["id"],
                user_id=row["user_id"],
                text=row["text"],
                topic=row["topic"],
                created_at=row["created_at"],
            )
