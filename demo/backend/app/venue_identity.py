"""Explicit current-identity corrections layered over immutable import snapshots."""
import json
from pathlib import Path
from .database import DEMO_ROOT

def updates(demo_root=None):
    path=Path(demo_root or DEMO_ROOT)/'data/venue_identity_updates.json'
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {'overrides':{},'aliases':{}}

def canonical_id(venue_id):return updates().get('aliases',{}).get(venue_id,venue_id)

def current_fields(row,demo_root=None):
    return {**row,**updates(demo_root).get('overrides',{}).get(row.get('id',row.get('venue_id')),{})}
