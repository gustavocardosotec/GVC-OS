"""Le a única fonte de versão do GVC OS."""
import json
from pathlib import Path


def get_product_version(default="desconhecida"):
    candidates = (Path("/opt/gvc/version.json"), Path(__file__).resolve().with_name("version.json"))
    for path in candidates:
        try:
            value = json.loads(path.read_text(encoding="utf-8")).get("version")
            if isinstance(value, str) and value.strip():
                return value.strip()
        except (OSError, ValueError, TypeError):
            continue
    return default
