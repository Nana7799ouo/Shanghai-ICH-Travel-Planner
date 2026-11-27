"""Program-owned routing snapshot, scoped to stable selected stop IDs."""
from pydantic import BaseModel,ConfigDict,Field,model_validator
from typing import Literal
STATUS=Literal['available','partial','unavailable','missing_key','invalid_key','quota_exceeded','rate_limited','no_route','invalid_location','mode_required']
class Strict(BaseModel):
 model_config=ConfigDict(extra='forbid',strict=True)
class RouteCost(Strict):
 transit_fare_cny:float|None=Field(ge=0,allow_inf_nan=False)
 taxi_fare_cny:float|None=Field(ge=0,allow_inf_nan=False)
 tolls_cny:float|None=Field(ge=0,allow_inf_nan=False)
class RouteStep(Strict):
 kind:Literal['walk','transit','railway','taxi']
 name:str='';from_name:str='';to_name:str='';instruction:str=''
 distance_m:float|None=Field(default=None,ge=0,allow_inf_nan=False)
 duration_seconds:float|None=Field(default=None,ge=0,allow_inf_nan=False)
 stop_count:int|None=Field(default=None,ge=0)
 alternatives:list[str]=Field(default_factory=list,max_length=5)
class RouteLeg(Strict):
 from_id:str;to_id:str;status:STATUS
 distance_m:float|None=Field(ge=0,allow_inf_nan=False)
 duration_seconds:float|None=Field(ge=0,allow_inf_nan=False)
 transit_lines:list[str];cost:RouteCost;error_code:str|None
 steps:list[RouteStep]=Field(default_factory=list,max_length=100)
 names_en:dict[str,str]=Field(default_factory=dict)
 fetched_at:str|None=None
 @model_validator(mode='after')
 def consistency(self):
  if self.status=='available' and (self.duration_seconds is None or self.distance_m is None):raise ValueError('Available leg needs duration and distance')
  if self.status!='available' and (self.steps or self.duration_seconds is not None or self.distance_m is not None or any(v is not None for v in self.cost.model_dump().values())):raise ValueError('Failed leg cannot carry route numbers')
  return self
class RoutingSnapshot(Strict):
 status:STATUS;source_name:Literal['AMap'];source_url:Literal['https://lbs.amap.com/api/webservice/guide/api/newroute']
 fetched_at:str|None;mode:Literal['walk','public_transit','taxi','driving','unknown'];coordinate_system:Literal['GCJ02']
 legs:list[RouteLeg]=Field(max_length=4);error_code:str|None
 @model_validator(mode='after')
 def consistency(self):
  states=[leg.status=='available' for leg in self.legs]
  if self.status=='available' and (not states or not all(states) or not self.fetched_at):raise ValueError('Incomplete available routes')
  if self.status=='partial' and (not any(states) or all(states) or not self.fetched_at):raise ValueError('Partial requires successful and failed legs')
  return self

def failed_snapshot(mode,code='unavailable'):
 return dict(status=code,source_name='AMap',source_url='https://lbs.amap.com/api/webservice/guide/api/newroute',fetched_at=None,mode=mode,coordinate_system='GCJ02',legs=[],error_code=code)

def query_points(points,mode,*,fresh=False):
 from app.amap_routes import get_routes
 routing=RoutingSnapshot.model_validate(get_routes(points,{'travel_mode':mode},fresh=fresh)).model_dump()
 for leg in routing['legs']:
  if leg['status']=='available':leg['fetched_at']=routing['fetched_at']
 return routing

def localize_route_names(routing,language):
 """Translate display names only; keep all API steps, numbers and ordering intact."""
 if not routing or language!='en':return routing
 import copy,re
 from .translation import translate
 result=copy.deepcopy(routing);names=[]
 for leg in result.get('legs',[]):
  for text in [*leg.get('transit_lines',[]),*[s.get(k,'') for s in leg.get('steps',[]) for k in ('name','from_name','to_name','instruction')],*[a for s in leg.get('steps',[]) for a in s.get('alternatives',[])]]:
   if re.search(r'[\u4e00-\u9fff]',text) and text not in names:names.append(text)
 mapped={}
 try:
  for index in range(0,len(names),20):
   group=names[index:index+20];values=translate(group,'en','output')
   mapped.update({key:value for key,value in zip(group,values) if not re.search(r'[\u4e00-\u9fff]',value)})
 except Exception:pass # Original place names are safer than invented translations.
 for leg in result.get('legs',[]):leg['names_en']={key:value for key,value in mapped.items()}
 return RoutingSnapshot.model_validate(result).model_dump()
def get_selected_routes(db,hotel,candidates,requirements):
 mode=requirements.get('travel_mode') or 'unknown'
 if mode=='unknown':return failed_snapshot(mode,'mode_required')
 from .theme_routes import route_venue
 points=[{k:hotel[k] for k in ('id','latitude','longitude')}]
 for candidate in candidates:
  venue=route_venue(db,candidate['id'])
  if venue is None:return failed_snapshot(mode,'invalid_location')
  points.append(dict(id=venue.id,latitude=venue.latitude,longitude=venue.longitude))
 if requirements.get('end_anchor')=='hotel':points.append(dict(points[0]))
 try:
  from app.amap_routes import get_routes
  return RoutingSnapshot.model_validate(get_routes(points,requirements)).model_dump()
 except Exception:return failed_snapshot(mode)

def get_followup_routes(previous, venue, hotel, requirements):
 mode=requirements.get('travel_mode') or 'unknown'
 points=[{key:item[key] for key in ('id','latitude','longitude')} for item in (previous,venue)]
 if requirements.get('end_anchor')=='hotel':
  points.append({key:hotel[key] for key in ('id','latitude','longitude')})
 try:
  from app.amap_routes import get_routes
  return RoutingSnapshot.model_validate(get_routes(points,requirements)).model_dump()
 except Exception:return failed_snapshot(mode)
