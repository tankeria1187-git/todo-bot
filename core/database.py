import sqlite3
from datetime import datetime

DB_PATH = "todo.db"


class TaskRepository:
    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    user_task_id INTEGER NOT NULL,
                    task TEXT NOT NULL,
                    completed BOOLEAN NOT NULL DEFAULT 0,
                    date_added TEXT NOT NULL,
                    deadline TEXT
                )
            """)
            conn.commit()

    def add_task(self, user_id, text, deadline=None):
        date_added = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT MAX(user_task_id) FROM tasks WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            next_user_id = (row[0] or 0) + 1
            cursor.execute(
                "INSERT INTO tasks (user_id, user_task_id, task, completed, date_added, deadline) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, next_user_id, text, False, date_added, deadline),
            )
            conn.commit()
            return next_user_id

    def get_all_tasks(self, user_id):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT user_task_id, task, completed, date_added, deadline FROM tasks WHERE user_id = ? ORDER BY user_task_id",
                (user_id,),
            )
            rows = cursor.fetchall()
            return [
                {
                    "id": row[0],
                    "task": row[1],
                    "completed": bool(row[2]),
                    "date_added": row[3],
                    "deadline": row[4],
                }
                for row in rows
            ]

    def delete_task(self, user_id, user_task_id):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM tasks WHERE user_task_id = ? AND user_id = ?",
                (user_task_id, user_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def mark_completed(self, user_id, user_task_id):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE tasks SET completed = 1 WHERE user_task_id = ? AND user_id = ?",
                (user_task_id, user_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def update_task_text(self, user_id, user_task_id, new_text):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE tasks SET task = ? WHERE user_task_id = ? AND user_id = ?",
                (new_text, user_task_id, user_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def get_stats(self, user_id):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM tasks WHERE user_id = ?", (user_id,))
            total = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM tasks WHERE user_id = ? AND completed = 1", (user_id,))
            completed = cursor.fetchone()[0]
            return {"total": total, "completed": completed, "active": total - completed}

    def clear_completed(self, user_id):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM tasks WHERE user_id = ? AND completed = 1", (user_id,))
            conn.commit()
            return cursor.rowcount

    def get_tasks_by_date(self, user_id, target_date):
        """Возвращает список задач на конкретную дату (формат YYYY-MM-DD)."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT user_task_id, task, completed, date_added, deadline "
                "FROM tasks WHERE user_id = ? AND deadline = ? ORDER BY user_task_id",
                (user_id, target_date),
            )
            rows = cursor.fetchall()
            return [
                {
                    "id": row[0],
                    "task": row[1],
                    "completed": bool(row[2]),
                    "date_added": row[3],
                    "deadline": row[4],
                }
                for row in rows
            ]