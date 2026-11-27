"""Explicit retirements override historical source snapshots; malformed registry fails closed."""
import json
from pathlib import Path
from .database import DEMO_ROOT

def retired_ids(demo_root=None):
    path=(Path(demo_root) if demo_root is not None else DEMO_ROOT)/'data/retired_venues.json'
    if not path.exists():return set()
    payload=json.loads(path.read_text(encoding='utf-8-sig'))
    rows=payload['venues']
    if payload.get('schema_version')!=1 or not isinstance(rows,list):raise ValueError('Invalid retired venue registry')
    ids=[item['id'] for item in rows]
    if any(not isinstance(id,str) or not id for id in ids) or len(ids)!=len(set(ids)):raise ValueError('Invalid retired venue IDs')
    return set(ids)
