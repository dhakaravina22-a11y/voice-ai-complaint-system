"""All SQL lives here. Nothing in this file makes business decisions."""
from __future__ import annotations

from datetime import datetime

from .database import Database
from .models import Approval, Category, Complaint, Priority, Role, User, Work


def _stamp(value):
    return value.isoformat() if isinstance(value, datetime) else value


def _when(value):
    return datetime.fromisoformat(value) if value else None


class _Repository:
    table = ""
    editable: set[str] = set()

    def __init__(self, db: Database):
        self.db = db

    def update(self, row_id: int, **values) -> None:
        unknown = set(values) - self.editable
        if unknown:
            raise ValueError(f"Cannot update {unknown}")
        columns = ", ".join(f"{name} = ?" for name in values)
        self.db.run(f"UPDATE {self.table} SET {columns} WHERE id = ?",
                    *map(_stamp, values.values()), row_id)


class UserRepository(_Repository):
    table = "users"
    editable = {"role", "manager_id", "active"}

    @staticmethod
    def _user(row) -> User | None:
        if row is None:
            return None
        data = dict(row)
        data["role"] = Role(data["role"])
        data["active"] = bool(data["active"])
        return User(**data)

    def add(self, name, email, password_hash, role: Role, manager_id=None) -> int:
        return self.db.run(
            "INSERT INTO users (name, email, password_hash, role, manager_id) VALUES (?,?,?,?,?)",
            name, email, password_hash, role, manager_id).lastrowid

    def get(self, user_id: int) -> User | None:
        return self._user(self.db.one("SELECT * FROM users WHERE id = ?", user_id))

    def by_email(self, email: str) -> User | None:
        return self._user(self.db.one("SELECT * FROM users WHERE email = ?", email))

    def all(self) -> list[User]:
        return [self._user(r) for r in self.db.all("SELECT * FROM users ORDER BY name")]

    def active_with_role(self, role: Role) -> list[User]:
        return [u for u in self.all() if u.role == role and u.active]

    def has_active_reports(self, user_id: int) -> bool:
        return bool(self.db.one("SELECT 1 FROM users WHERE manager_id = ? AND active = 1", user_id))


class CategoryRepository(_Repository):
    table = "categories"
    editable = {"name", "active"}

    @staticmethod
    def _category(row) -> Category | None:
        return Category(row["id"], row["name"], bool(row["active"])) if row else None

    def add(self, name: str) -> int:
        return self.db.run("INSERT INTO categories (name) VALUES (?)", name).lastrowid

    def all(self, active_only: bool = False) -> list[Category]:
        rows = self.db.all("SELECT * FROM categories ORDER BY name = 'Other', name")
        return [c for c in map(self._category, rows) if c.active or not active_only]

    def by_name(self, name: str) -> Category | None:
        return self._category(self.db.one("SELECT * FROM categories WHERE name = ?", name))


class ComplaintRepository(_Repository):
    table = "complaints"
    editable = {"approver_id", "agent_id", "category_id", "priority", "approval", "work",
                "rejection_reason", "waiting_since", "resolved_at"}
    _SELECT = """
        SELECT c.*, k.name AS category, e.name AS employee_name,
               m.name AS approver_name, a.name AS agent_name
        FROM complaints c
        JOIN categories k ON k.id = c.category_id
        JOIN users e ON e.id = c.employee_id
        JOIN users m ON m.id = c.approver_id
        LEFT JOIN users a ON a.id = c.agent_id
    """
    _FILTERS = {"employee_id": "c.employee_id", "approver_id": "c.approver_id",
                "agent_id": "c.agent_id", "approval": "c.approval", "work": "c.work",
                "priority": "c.priority", "category": "k.name"}

    @staticmethod
    def _complaint(row) -> Complaint | None:
        if row is None:
            return None
        data = dict(row)
        data["priority"] = Priority(data["priority"])
        data["approval"] = Approval(data["approval"])
        data["work"] = Work(data["work"])
        for name in ("created_at", "waiting_since", "resolved_at"):
            data[name] = _when(data[name])
        return Complaint(**data)

    def add(self, **values) -> int:
        names = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        return self.db.run(f"INSERT INTO complaints ({names}) VALUES ({marks})",
                           *map(_stamp, values.values())).lastrowid

    def get(self, complaint_id: int) -> Complaint | None:
        return self._complaint(self.db.one(self._SELECT + " WHERE c.id = ?", complaint_id))

    def by_key(self, key: str) -> Complaint | None:
        return self._complaint(self.db.one(self._SELECT + " WHERE c.submission_key = ?", key))

    def find(self, **filters) -> list[Complaint]:
        """List complaints, newest first. Filters set to None are ignored."""
        used = {k: v for k, v in filters.items() if v is not None}
        where = " AND ".join(f"{self._FILTERS[k]} = ?" for k in used)
        sql = self._SELECT + (f" WHERE {where}" if where else "") + " ORDER BY c.id DESC"
        return [self._complaint(r) for r in self.db.all(sql, *used.values())]


class ActivityRepository(_Repository):
    """Comments, history, notifications and reminders."""

    def add_comment(self, complaint_id, author_id, text, now) -> None:
        self.db.run("INSERT INTO comments (complaint_id, author_id, text, created_at) VALUES (?,?,?,?)",
                    complaint_id, author_id, text, _stamp(now))

    def comments(self, complaint_id) -> list:
        return self.db.all("SELECT c.*, u.name AS author FROM comments c JOIN users u "
                           "ON u.id = c.author_id WHERE complaint_id = ? ORDER BY c.id", complaint_id)

    def add_history(self, complaint_id, actor, action, now) -> None:
        self.db.run("INSERT INTO history (complaint_id, actor, action, created_at) VALUES (?,?,?,?)",
                    complaint_id, actor, action, _stamp(now))

    def history(self, complaint_id) -> list:
        return self.db.all("SELECT * FROM history WHERE complaint_id = ? ORDER BY id", complaint_id)

    def add_notification(self, user_id, message, now) -> None:
        self.db.run("INSERT INTO notifications (user_id, message, created_at) VALUES (?,?,?)",
                    user_id, message, _stamp(now))

    def unread_count(self, user_id) -> int:
        return self.db.one("SELECT COUNT(*) AS n FROM notifications "
                           "WHERE user_id = ? AND is_read = 0", user_id)["n"]

    def notifications(self, user_id, limit=20) -> list:
        return self.db.all("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                           user_id, limit)

    def mark_read(self, user_id) -> None:
        self.db.run("UPDATE notifications SET is_read = 1 WHERE user_id = ?", user_id)

    def last_reminder(self, complaint_id, kind) -> datetime | None:
        row = self.db.one("SELECT sent_at FROM reminders WHERE complaint_id = ? AND kind = ?",
                          complaint_id, kind)
        return _when(row["sent_at"]) if row else None

    def set_reminder(self, complaint_id, kind, now) -> None:
        self.db.run("INSERT OR REPLACE INTO reminders VALUES (?,?,?)", complaint_id, kind, _stamp(now))
