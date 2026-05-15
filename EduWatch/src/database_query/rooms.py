from src.database_query.auth import connect


def list_rooms(building_id: int | None = None, include_deleted: bool = False):
    clauses = []
    params: list[object] = []
    if building_id is not None:
        clauses.append("building_id=?")
        params.append(building_id)
    if not include_deleted:
        clauses.append("is_deleted=0")
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect() as conn:
        return [dict(row) for row in conn.execute(f"SELECT * FROM Rooms{where}", params).fetchall()]


def add_room(building_id: int, ten_phong: str) -> int:
    with connect() as conn:
        cursor = conn.execute("INSERT INTO Rooms (building_id, ten_phong) VALUES (?, ?)", (building_id, ten_phong))
        conn.commit()
        return int(cursor.lastrowid)


def soft_delete_room(room_id: int) -> None:
    with connect() as conn:
        conn.execute("UPDATE Rooms SET is_deleted=1 WHERE id=?", (room_id,))
        conn.commit()
