"""Exact-ID cultural corpus is available even when embedding retrieval is cold."""
import json
from .database import DEMO_ROOT
from .retirement import retired_ids

def documents(venue_id=None):
    if venue_id in retired_ids():return []
    path=DEMO_ROOT/'data/knowledge_processed/venue_corpus.json'
    if not path.exists():return []
    docs=json.loads(path.read_text(encoding='utf-8'))['documents']
    return [d for d in docs if d.get('venue_id') not in retired_ids() and (venue_id is None or d.get('venue_id')==venue_id)]
