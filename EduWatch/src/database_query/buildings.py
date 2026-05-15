from src.database_query.auth import connect


def list_buildings(include_deleted: bool = False):
    query = "SELECT * FROM Buildings" if include_deleted else "SELECT * FROM Buildings WHERE is_deleted=0"
    with connect() as conn:
        return [dict(row) for row in conn.execute(query).fetchall()]


def add_building(ten_toa: str) -> int:
    with connect() as conn:
        cursor = conn.execute("INSERT INTO Buildings (ten_toa) VALUES (?)", (ten_toa,))
        conn.commit()
        return int(cursor.lastrowid)


def soft_delete_building(building_id: int) -> None:
    with connect() as conn:
        conn.execute("UPDATE Buildings SET is_deleted=1 WHERE id=?", (building_id,))
        conn.commit()
