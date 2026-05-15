from view.dashboard import DB_PATH, ensure_schema


def main() -> None:
    ensure_schema()
    print(f"Database is ready: {DB_PATH}")


if __name__ == "__main__":
    main()
