"""Only reuse English copy for the exact Chinese text it was checked against."""
from functools import lru_cache
from hashlib import sha256
import json
from .database import DEMO_ROOT

PATH=DEMO_ROOT/'data/translations/venue_operations_en.json'

@lru_cache(maxsize=2)
def _read(mtime):
    return json.loads(PATH.read_text(encoding='utf-8'))['translations']

def cached_details(source):
    if not PATH.exists():return None
    entry=_read(PATH.stat().st_mtime_ns).get(sha256(source.encode('utf-8')).hexdigest())
    return entry.get('english') if entry and entry.get('source')==source else None
