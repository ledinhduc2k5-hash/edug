from src.utils.config import CAPTURE_DIR


def save_alert_placeholder(alert_id: str) -> str:
    CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
    path = CAPTURE_DIR / f"{alert_id}.txt"
    path.write_text("placeholder capture", encoding="utf-8")
    return str(path)

