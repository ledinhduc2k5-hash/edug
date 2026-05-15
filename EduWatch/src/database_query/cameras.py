from src.database_query.auth import connect


def list_cameras(room_id: int | None = None):
    if room_id is None:
        query = "SELECT * FROM Cameras"
        params: tuple[object, ...] = ()
    else:
        query = "SELECT * FROM Cameras WHERE room_id=?"
        params = (room_id,)
    with connect() as conn:
        return [dict(row) for row in conn.execute(query, params).fetchall()]


def add_camera(room_id: int, vi_tri_goc: str, video_source: str, status: int = 1) -> int:
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO Cameras (room_id, vi_tri_goc, video_source, status) VALUES (?, ?, ?, ?)",
            (room_id, vi_tri_goc, video_source, status),
        )
        conn.commit()
        return int(cursor.lastrowid)


def update_camera_status(camera_id: int, status: int) -> None:
    with connect() as conn:
        conn.execute("UPDATE Cameras SET status=? WHERE id=?", (status, camera_id))
        conn.commit()
