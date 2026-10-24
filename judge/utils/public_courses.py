"""Release-time snapshot of approved Portal content; no network request at render time."""
import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def public_courses():
    path = Path(__file__).resolve().parents[2] / 'resources/csat-public/courses/catalog.json'
    return json.loads(path.read_text(encoding='utf-8'))
