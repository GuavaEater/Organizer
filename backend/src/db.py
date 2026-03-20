"""
SQLite database module for Organizer.
Handles all database operations for tasks, reminders, and processed emails.
"""

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Generator, Optional

# Thread-local storage for connections
_local = threading.local()

# Default database path
DEFAULT_DB_PATH = Path.home() / ".organizer" / "organizer.db"


def get_db_path() -> Path:
    """Get the database path, creating the directory if needed."""
    db_path = DEFAULT_DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


def get_connection() -> sqlite3.Connection:
    """Get a thread-local database connection."""
    if not hasattr(_local, "connection") or _local.connection is None:
        db_path = get_db_path()
        _local.connection = sqlite3.connect(str(db_path), check_same_thread=False)
        _local.connection.row_factory = sqlite3.Row
        _local.connection.execute("PRAGMA foreign_keys = ON")
    return _local.connection


@contextmanager
def get_cursor() -> Generator[sqlite3.Cursor, None, None]:
    """Context manager for database cursor with auto-commit."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()


def init_db() -> None:
    """Initialize the database schema."""
    with get_cursor() as cursor:
        # Tasks table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                priority INTEGER DEFAULT 2 CHECK (priority BETWEEN 1 AND 3),
                due_date TEXT,
                status TEXT DEFAULT 'pending_review' 
                    CHECK (status IN ('pending_review', 'approved', 'completed', 'dismissed')),
                category TEXT,
                source_email_id TEXT,
                critical_dates TEXT,  -- JSON array
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Reminders table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                remind_at TEXT NOT NULL,
                fired INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
            )
        """)

        # Processed emails table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS processed_emails (
                email_id TEXT PRIMARY KEY,
                subject TEXT,
                sender TEXT,
                sender_email TEXT,
                received_at TEXT,
                processed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                relevance_score INTEGER,
                relevant INTEGER DEFAULT 0
            )
        """)

        # Index for faster queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_reminders_remind_at ON reminders(remind_at, fired)
        """)


# --- Task Operations ---

def create_task(
    title: str,
    description: str | None = None,
    priority: int = 2,
    due_date: str | None = None,
    category: str | None = None,
    source_email_id: str | None = None,
    critical_dates: str | None = None,
) -> int:
    """Create a new task and return its ID."""
    with get_cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO tasks (title, description, priority, due_date, category, source_email_id, critical_dates)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (title, description, priority, due_date, category, source_email_id, critical_dates),
        )
        return cursor.lastrowid  # type: ignore


def get_task(task_id: int) -> Optional[dict[str, Any]]:
    """Get a single task by ID."""
    with get_cursor() as cursor:
        cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_tasks(
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Get tasks, optionally filtered by status."""
    with get_cursor() as cursor:
        if status:
            cursor.execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY priority, due_date LIMIT ? OFFSET ?",
                (status, limit, offset),
            )
        else:
            cursor.execute(
                "SELECT * FROM tasks ORDER BY priority, due_date LIMIT ? OFFSET ?",
                (limit, offset),
            )
        return [dict(row) for row in cursor.fetchall()]


def update_task(task_id: int, **kwargs: Any) -> bool:
    """Update a task's fields."""
    if not kwargs:
        return False
    
    allowed = {"title", "description", "priority", "due_date", "status", "category", "critical_dates"}
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    
    if not fields:
        return False
    
    fields["updated_at"] = datetime.utcnow().isoformat()
    
    set_clause = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [task_id]
    
    with get_cursor() as cursor:
        cursor.execute(f"UPDATE tasks SET {set_clause} WHERE id = ?", values)
        return cursor.rowcount > 0


def delete_task(task_id: int) -> bool:
    """Delete a task (cascades to reminders)."""
    with get_cursor() as cursor:
        cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cursor.rowcount > 0


def approve_task(task_id: int, reminder_datetime: str | None = None) -> bool:
    """Approve a task and optionally create a reminder."""
    success = update_task(task_id, status="approved")
    if success and reminder_datetime:
        create_reminder(task_id, reminder_datetime)
    return success


# --- Reminder Operations ---

def create_reminder(task_id: int, remind_at: str) -> int:
    """Create a reminder for a task."""
    with get_cursor() as cursor:
        cursor.execute(
            "INSERT INTO reminders (task_id, remind_at) VALUES (?, ?)",
            (task_id, remind_at),
        )
        return cursor.lastrowid  # type: ignore


def get_pending_reminders(before: str | None = None) -> list[dict[str, Any]]:
    """Get unfired reminders, optionally before a certain datetime."""
    with get_cursor() as cursor:
        if before:
            cursor.execute(
                """
                SELECT r.*, t.title as task_title, t.description as task_description
                FROM reminders r
                JOIN tasks t ON r.task_id = t.id
                WHERE r.fired = 0 AND r.remind_at <= ?
                ORDER BY r.remind_at
                """,
                (before,),
            )
        else:
            cursor.execute(
                """
                SELECT r.*, t.title as task_title, t.description as task_description
                FROM reminders r
                JOIN tasks t ON r.task_id = t.id
                WHERE r.fired = 0
                ORDER BY r.remind_at
                """
            )
        return [dict(row) for row in cursor.fetchall()]


def mark_reminder_fired(reminder_id: int) -> bool:
    """Mark a reminder as fired."""
    with get_cursor() as cursor:
        cursor.execute("UPDATE reminders SET fired = 1 WHERE id = ?", (reminder_id,))
        return cursor.rowcount > 0


def get_reminders_for_task(task_id: int) -> list[dict[str, Any]]:
    """Get all reminders for a specific task."""
    with get_cursor() as cursor:
        cursor.execute(
            "SELECT * FROM reminders WHERE task_id = ? ORDER BY remind_at",
            (task_id,),
        )
        return [dict(row) for row in cursor.fetchall()]


# --- Processed Email Operations ---

def mark_email_processed(
    email_id: str,
    subject: str,
    sender: str,
    sender_email: str,
    received_at: str,
    relevance_score: int = 0,
    relevant: bool = False,
) -> None:
    """Mark an email as processed."""
    with get_cursor() as cursor:
        cursor.execute(
            """
            INSERT OR REPLACE INTO processed_emails 
            (email_id, subject, sender, sender_email, received_at, relevance_score, relevant, processed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                email_id,
                subject,
                sender,
                sender_email,
                received_at,
                relevance_score,
                1 if relevant else 0,
                datetime.utcnow().isoformat(),
            ),
        )


def is_email_processed(email_id: str) -> bool:
    """Check if an email has already been processed."""
    with get_cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM processed_emails WHERE email_id = ?",
            (email_id,),
        )
        return cursor.fetchone() is not None


def get_processed_emails(
    limit: int = 100,
    offset: int = 0,
    relevant_only: bool = False,
) -> list[dict[str, Any]]:
    """Get processed emails list."""
    with get_cursor() as cursor:
        if relevant_only:
            cursor.execute(
                """
                SELECT * FROM processed_emails 
                WHERE relevant = 1 
                ORDER BY processed_at DESC 
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            )
        else:
            cursor.execute(
                """
                SELECT * FROM processed_emails 
                ORDER BY processed_at DESC 
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            )
        return [dict(row) for row in cursor.fetchall()]


def get_processing_stats() -> dict[str, Any]:
    """Get statistics about email processing."""
    with get_cursor() as cursor:
        cursor.execute("SELECT COUNT(*) as total FROM processed_emails")
        total = cursor.fetchone()["total"]
        
        cursor.execute("SELECT COUNT(*) as relevant FROM processed_emails WHERE relevant = 1")
        relevant = cursor.fetchone()["relevant"]
        
        cursor.execute("SELECT MAX(processed_at) as last_run FROM processed_emails")
        last_run = cursor.fetchone()["last_run"]
        
        return {
            "total_processed": total,
            "relevant_count": relevant,
            "last_run": last_run,
        }
