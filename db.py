
import aiosqlite

DB_PATH = "thoughts.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS thoughts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                text TEXT NOT NULL,
                topic TEXT,
                reply_to INTEGER,
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS supports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thought_id INTEGER,
                supporter_id INTEGER,
                text TEXT,
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)
        await db.commit()

async def save_thought(user_id, text, topic=None, reply_to=None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO thoughts (user_id, text, topic, reply_to) VALUES (?, ?, ?, ?);", (user_id, text, topic, reply_to))
        await db.commit()

async def get_random_thought():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id, text FROM thoughts ORDER BY RANDOM() LIMIT 1;") as cursor:
            row = await cursor.fetchone()
            return row if row else None

async def get_thought_author(thought_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT user_id FROM thoughts WHERE id = ?;", (thought_id,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None

async def save_support(thought_id, supporter_id, text):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO supports (thought_id, supporter_id, text) VALUES (?, ?, ?)",
            (thought_id, supporter_id, text)
        )
        await db.commit()

async def count_supports(thought_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM supports WHERE thought_id = ?",
            (thought_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

async def get_user_thoughts(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT text FROM thoughts WHERE user_id = ? ORDER BY id DESC",
            (user_id,)
        ) as cursor:
            return [row[0] async for row in cursor]

async def get_support_replies(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT t2.text
            FROM thoughts t1
            JOIN thoughts t2 ON t2.reply_to = t1.id
            WHERE t1.user_id = ?
            ORDER BY t2.timestamp DESC
        """, (user_id,)) as cursor:
            return [row[0] async for row in cursor]
