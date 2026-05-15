import logging
from pathlib import Path


LOG_DIR = Path(__file__).resolve().parents[2] / "data"
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=LOG_DIR / "eduwatch.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger("eduwatch")

