import aiosqlite
import logging
from typing import Optional, List, Tuple

logger = logging.getLogger("TelegramBot")

class DatabaseManager:
    def __init__(self, db_path: str = "bot_sessions.db"):
        self.db_path = db_path

    async def init_db(self):
        """Initialize the database tables."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS accounts (
                    phone_number TEXT PRIMARY KEY,
                    session_string TEXT,
                    api_id INTEGER,
                    api_hash TEXT,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await db.commit()
            logger.info("Database initialized.")

    async def add_account(self, phone: str, session: str, api_id: int, api_hash: str):
        """Add a new account to the database."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO accounts (phone_number, session_string, api_id, api_hash, status) VALUES (?, ?, ?, ?, 'active')",
                (phone, session, api_id, api_hash)
            )
            await db.commit()
            logger.info(f"Account {phone} added to database.")

    async def get_active_accounts(self) -> List[Tuple[str, str, int, str]]:
        """Retrieve all active accounts."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT phone_number, session_string, api_id, api_hash FROM accounts WHERE status = 'active'") as cursor:
                return await cursor.fetchall()

    async def update_status(self, phone: str, status: str):
        """Update the status of an account (e.g., 'banned')."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE accounts SET status = ? WHERE phone_number = ?", (status, phone))
            await db.commit()
            logger.info(f"Account {phone} status updated to {status}.")
