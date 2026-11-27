"""Nearby category choices, with bounded route checks; never invent availability."""
from copy import deepcopy
from math import ceil
from .planner_routing import get_selected_routes
from .bilingual import resource_display

def check_alternative_routes(db,hotel,alternatives,requirements,language='zh'):
 result=deepcopy(alternatives);checked={}
 examples={v['id']:v for group in result for v in group.get('venues',[])}
 for id in sorted(examples,key=lambda id:examples[id]['distance_km'])[:3]:
  try:
   route=get_selected_routes(db,hotel,[examples[id]],requirements)
   if route['status']=='available':
    minutes=sum(ceil(leg['duration_seconds']/60) for leg in route['legs'])
    checked[id]=dict(route_status='reachable' if minutes<requirements['duration_minutes'] else 'exceeds_time_budget',travel_minutes=minutes,includes_return=requirements.get('end_anchor')=='hotel')
   else:checked[id]=dict(route_status=route['status'],travel_minutes=None)
  except Exception:checked[id]=dict(route_status='unavailable',travel_minutes=None)
 for group in result:
  group['name']=group.get('name_en',group['name']) if language=='en' else group['name']
  for venue in group.get('venues',[]):
   venue.update(checked.get(venue['id'],dict(route_status='not_checked',travel_minutes=None)))
   venue.update(resource_display('venue',venue['id'],venue['name'],venue.get('address',''),language))
  group['venues']=[v for v in group.get('venues',[]) if v['route_status']!='exceeds_time_budget']
 return [group for group in result if group['venues']]
