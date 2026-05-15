import hashlib
import sqlite3
from typing import Any

from src.utils.config import DB_PATH


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_user_by_code(ma_nguoi_dung: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM Users WHERE ma_nguoi_dung=? AND status=1",
            (ma_nguoi_dung,),
        ).fetchone()
        return dict(row) if row else None


def verify_login(ma_nguoi_dung: str, password: str) -> dict[str, Any] | None:
    user = get_user_by_code(ma_nguoi_dung)
    if not user or user["password"] != hash_password(password):
        return None
    return user


def create_user(data: dict[str, Any]) -> int:
    with connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO Users
            (ma_nguoi_dung, password, role, ho_ten, ngay_sinh, gioi_tinh, email, so_dien_thoai, anh_dai_dien, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["ma_nguoi_dung"],
                hash_password(data["password"]),
                data.get("role", 1),
                data["ho_ten"],
                data.get("ngay_sinh"),
                data.get("gioi_tinh"),
                data.get("email"),
                data.get("so_dien_thoai"),
                data.get("anh_dai_dien", "data/avatars/default.png"),
                data.get("status", 1),
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)
