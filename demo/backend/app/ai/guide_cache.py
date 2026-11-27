"""Short-lived cache of public, standard venue guides; no user questions or accounts."""
from collections import OrderedDict
from copy import deepcopy
from datetime import datetime
from zoneinfo import ZoneInfo
from threading import Lock
import time
from .providers import DEMO

TTL=1800
_CACHE=OrderedDict();_LOCK=Lock()

def cache_key(venue,language):
 paths=['docs/prompts/ICH_CULTURAL_GUIDE_PROMPT.md','data/knowledge_processed/documents.json','data/knowledge_processed/venue_corpus.json','data/knowledge_processed/venue_operations.json','data/translations/documents_en.json','data/translations/venues_en.csv','data/venue_identity_updates.json']
 versions=[]
 for relative in paths:
  try:s=(DEMO/relative).stat();versions.append((relative,s.st_mtime_ns,s.st_size))
  except OSError:versions.append((relative,None,None))
 return venue.id,venue.name,getattr(venue,'address',''),language,datetime.now(ZoneInfo('Asia/Shanghai')).date().isoformat(),tuple(versions)

def read(key):
 with _LOCK:
  item=_CACHE.get(key)
  if item and time.monotonic()-item[0]<TTL:
   _CACHE.move_to_end(key);return deepcopy(item[1])
  _CACHE.pop(key,None)

def write(key,snapshot):
 if snapshot['result'].get('status')!='answered':return
 with _LOCK:
  _CACHE[key]=(time.monotonic(),deepcopy(snapshot));_CACHE.move_to_end(key)
  while len(_CACHE)>64:_CACHE.popitem(last=False)
