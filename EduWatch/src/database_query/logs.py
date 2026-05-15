from src.database_query.auth import connect


def list_violation_logs(include_false_ai: bool = False):
    where = "" if include_false_ai else "WHERE is_confirmed != -1"
    with connect() as conn:
        return [dict(row) for row in conn.execute(f"SELECT * FROM Violation_Logs {where} ORDER BY created_at DESC").fetchall()]


def confirm_violation(log_id: int, teacher_note: str = "") -> None:
    with connect() as conn:
        conn.execute("UPDATE Violation_Logs SET is_confirmed=1, teacher_note=? WHERE id=?", (teacher_note, log_id))
        conn.commit()


def mark_false_ai(log_id: int) -> None:
    with connect() as conn:
        conn.execute("UPDATE Violation_Logs SET is_confirmed=-1 WHERE id=?", (log_id,))
        conn.commit()
