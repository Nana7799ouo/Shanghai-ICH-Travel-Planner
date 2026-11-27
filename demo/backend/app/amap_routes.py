"""Optional bounded AMap route snapshots; credentials never enter output."""
import copy
import json
import logging
import math
import threading
import time
from collections import OrderedDict, deque
from contextlib import contextmanager
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler
DOC='https://lbs.amap.com/api/webservice/guide/api/newroute'
PATHS={'walk':'walking','taxi':'driving','driving':'driving','public_transit':'transit/integrated'}
CACHE=OrderedDict()
LOCK=threading.Lock()
REQUEST_LIMIT=3
REQUEST_WINDOW=1.05
REQUEST_SLOTS=threading.BoundedSemaphore(REQUEST_LIMIT)
REQUEST_STARTS=deque()
REQUEST_LOCK=threading.Lock()
QPS_ERRORS={'10014','10015','10019','10020','10021','10029'}
RATE_ERRORS=QPS_ERRORS|{'10004'}
logger=logging.getLogger(__name__)
class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs): return None
class ProviderError(Exception):
 def __init__(self,code,infocode=None):
  self.code=code
  self.infocode=infocode


@contextmanager
def _request_slot(deadline):
 # Share the provider's three slots across simultaneous trips and coordinate conversion.
 if not REQUEST_SLOTS.acquire(timeout=max(0,deadline-time.monotonic())):
  raise ProviderError('rate_limited')
 try:
  while True:
   with REQUEST_LOCK:
    now=time.monotonic()
    if now>=deadline:
     raise ProviderError('rate_limited')
    while REQUEST_STARTS and now-REQUEST_STARTS[0]>=REQUEST_WINDOW:
     REQUEST_STARTS.popleft()
    if len(REQUEST_STARTS)<REQUEST_LIMIT:
     REQUEST_STARTS.append(now)
     break
    wait=REQUEST_STARTS[0]+REQUEST_WINDOW-now
   if wait>=deadline-now:
    raise ProviderError('rate_limited')
   time.sleep(wait)
  yield
 finally:
  REQUEST_SLOTS.release()

def _key():
 from .amap_credentials import get_key
 return get_key()
def _request(path,params,key,deadline):
 if path not in {'/v3/assistant/coordinate/convert',*[f'/v5/direction/{v}' for v in PATHS.values()]}: raise ProviderError('unavailable')
 url='https://restapi.amap.com'+path+'?'+urlencode(dict(params,key=key,output='JSON'))
 with _request_slot(deadline):
  remaining=deadline-time.monotonic()
  if remaining<=0: raise ProviderError('unavailable')
  with build_opener(NoRedirect()).open(url,timeout=min(4,remaining)) as response:
   raw=response.read(262145)
   if len(raw)>262144: raise ProviderError('unavailable')
 data=json.loads(raw)
 if data.get('status')!='1':
  info=str(data.get('infocode',''))
  code='unavailable'
  if info in RATE_ERRORS:code='rate_limited'
  elif info in {'10003','10010','10044'}:code='quota_exceeded'
  elif info in {'10001','10002','10005','10006','10007','10008','10009','10012','10013'}:code='invalid_key'
  safe_info=info if len(info)==5 and info.isascii() and info.isdigit() else None
  logger.log(logging.WARNING if safe_info and code in {'rate_limited','quota_exceeded'} else logging.DEBUG,
             'AMap %s returned %s (%s)',path,safe_info,code)
  raise ProviderError(code,safe_info)
 return data


def _request_with_qps_retry(path,params,key,deadline):
 try:
  return _request(path,params,key,deadline)
 except ProviderError as exc:
  if exc.infocode not in QPS_ERRORS or time.monotonic()+REQUEST_WINDOW>=deadline:
   raise
 time.sleep(REQUEST_WINDOW)
 return _request(path,params,key,deadline)

def _number(value):
 if isinstance(value,bool) or not isinstance(value,(str,int,float)) or value=='': return None
 try: n=float(value)
 except (ValueError,TypeError): return None
 return n if math.isfinite(n) and n>=0 else None

def _obj(value):return value if isinstance(value,dict) else {}
def _text(value):return value.strip()[:500] if isinstance(value,str) else ''
def _duration(value):
 value=_obj(value)
 return _number(_obj(value.get('cost')).get('duration')) if _number(value.get('duration')) is None else _number(value.get('duration'))
def _route_steps(path,mode):
 result=[]
 def add(kind,raw,**fields):
  raw=_obj(raw)
  result.append(dict(kind=kind,name='',from_name='',to_name='',instruction='',distance_m=_number(raw.get('distance',raw.get('step_distance'))),duration_seconds=_duration(raw),stop_count=None,alternatives=[])|fields)
 if mode!='public_transit':
  for raw in (path.get('steps') or [])[:100]:
   if not isinstance(raw,dict):continue
   add('walk' if mode=='walk' else 'taxi',raw,instruction=_text(raw.get('instruction')))
  return result
 for segment in (path.get('segments') or [])[:30]:
  if not isinstance(segment,dict):continue
  walking=_obj(segment.get('walking'))
  if walking and (walking.get('steps') or (_number(walking.get('distance')) or 0)>0):
   add('walk',walking)
  bus=_obj(segment.get('bus'));lines=[line for line in bus.get('buslines',bus.get('steps',[])) or [] if isinstance(line,dict)]
  if lines:
   # Pick one coherent option. Alternatives in this segment are NOT transfers.
   line=lines[0];count=_number(line.get('via_num'))
   add('transit',line,name=_text(line.get('name')),from_name=_text(_obj(line.get('departure_stop')).get('name')),to_name=_text(_obj(line.get('arrival_stop')).get('name')),stop_count=int(count)+1 if count is not None else None,alternatives=[_text(v.get('name')) for v in lines[1:5] if _text(v.get('name'))])
  railway=_obj(segment.get('railway'))
  if railway:
   add('railway',railway,name=_text(railway.get('name')),from_name=_text(_obj(railway.get('departure_stop')).get('name')),to_name=_text(_obj(railway.get('arrival_stop')).get('name')))
  taxi=_obj(segment.get('taxi'))
  if taxi:add('taxi',taxi,from_name=_text(taxi.get('startname')),to_name=_text(taxi.get('endname')))
 return result[:100]

def _parse(data,mode):
 route=data.get('route') or {}; choices=route.get('transits' if mode=='public_transit' else 'paths') or []
 if not isinstance(choices,list) or not choices or not isinstance(choices[0],dict): raise ProviderError('no_route')
 path=choices[0]; cost=path.get('cost') if isinstance(path.get('cost'),dict) else {}; rc=route.get('cost') if isinstance(route.get('cost'),dict) else {}
 duration=_number(cost.get('duration')); distance=_number(path.get('distance'))
 if duration is None or distance is None: raise ProviderError('no_route')
 lines=[]
 for segment in path.get('segments') or []:
  bus=segment.get('bus') or {}
  alternatives=[]
  for line in bus.get('buslines') or []:
   name=line.get('name')
   if isinstance(name,str) and len(name)<=120 and name not in alternatives: alternatives.append(name)
  # Multiple buslines in one segment are alternatives between the same stops,
  # not additional transfers. Keep alternatives grouped; arrows join segments.
  if alternatives: lines.append(' / '.join(alternatives[:5]))
 fare=_number(cost.get('transit_fee')) if mode=='public_transit' else None
 return dict(distance_m=distance,duration_seconds=duration,transit_lines=lines[:20],steps=_route_steps(path,mode),cost=dict(transit_fare_cny=fare,taxi_fare_cny=_number(route.get('taxi_cost')) if mode=='taxi' else None,tolls_cny=_number(cost.get('tolls')) if mode in ('taxi','driving') else None))

def get_routes(points,requirements,*,fresh=False):
 mode=requirements.get('travel_mode','unknown')
 result=dict(status='unavailable',source_name='AMap',source_url=DOC,fetched_at=None,mode=mode,coordinate_system='GCJ02',legs=[],error_code=None)
 def fail(code): result.update(status=code,error_code=code); return result
 if mode not in PATHS: return fail('mode_required')
 if not isinstance(points,list) or not 2<=len(points)<=5: return fail('invalid_location')
 try:
  for p in points:
   for field,limit in [('latitude',90),('longitude',180)]:
    v=p[field]
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>limit: return fail('invalid_location')
   if not isinstance(p['id'],str): return fail('invalid_location')
 except (KeyError,TypeError): return fail('invalid_location')
 try: key=_key()
 except Exception: return fail('missing_key')
 if not key: return fail('missing_key')
 cachekey=(mode,tuple((p['id'],p['longitude'],p['latitude']) for p in points))
 with LOCK:
  if not fresh and cachekey in CACHE and time.monotonic()-CACHE[cachekey][0]<300: return copy.deepcopy(CACHE[cachekey][1])
 deadline=time.monotonic()+12
 try:
  conversion=_request_with_qps_retry('/v3/assistant/coordinate/convert',dict(locations='|'.join(f"{p['longitude']:.6f},{p['latitude']:.6f}" for p in points),coordsys='gps'),key,deadline)
  coords=conversion['locations'].split(';')
  if len(coords)!=len(points): raise ProviderError('invalid_location')
  normalized=[]
  for c in coords:
   lon,lat=map(float,c.split(','))
   if not math.isfinite(lon) or not math.isfinite(lat) or abs(lon)>180 or abs(lat)>90: raise ProviderError('invalid_location')
   normalized.append(f'{lon:.6f},{lat:.6f}')
  coords=normalized
  for i in range(len(points)-1):
   leg=dict(from_id=points[i]['id'],to_id=points[i+1]['id'],status='unavailable',distance_m=None,duration_seconds=None,transit_lines=[],cost=dict(transit_fare_cny=None,taxi_fare_cny=None,tolls_cny=None),error_code=None)
   try:
    params=dict(origin=coords[i],destination=coords[i+1],show_fields='cost')
    if mode=='public_transit': params.update(city1='021',city2='021')
    leg.update(_parse(_request_with_qps_retry('/v5/direction/'+PATHS[mode],params,key,deadline),mode),status='available')
   except ProviderError as exc: leg.update(status=exc.code,error_code=exc.code)
   except Exception: leg.update(error_code='unavailable')
   result['legs'].append(leg)
  available=sum(l['status']=='available' for l in result['legs'])
  result.update(status='available' if available==len(result['legs']) else 'partial' if available else 'unavailable',fetched_at=datetime.now(timezone.utc).isoformat())
  if not available: result['error_code']=result['legs'][0]['error_code']
  if result['status']=='available':
   with LOCK:
    CACHE[cachekey]=(time.monotonic(),copy.deepcopy(result)); CACHE.move_to_end(cachekey)
    while len(CACHE)>128: CACHE.popitem(last=False)
 except ProviderError as exc: return fail(exc.code)
 except Exception: return fail('unavailable')
 return result
