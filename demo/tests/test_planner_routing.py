import sys,unittest,copy
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from test_plan_a_contract import fixture
from app.ai.plan_a import build_plan_a,PlanEnvelopeV1
from app.ai.planner_routing import RoutingSnapshot,failed_snapshot,get_selected_routes

def snapshot(seconds=61,mode='public_transit'):
 r=failed_snapshot(mode);r.update(status='available',fetched_at='2026-11-06T00:00:00Z',error_code=None,legs=[dict(from_id='SIM-H',to_id='SIM-V',status='available',distance_m=1000.0,duration_seconds=float(seconds),transit_lines=['Bus 1'],cost=dict(transit_fare_cny=2.0,taxi_fare_cny=None,tolls_cny=None),error_code=None)])
 return r
class RoutingTests(unittest.TestCase):
 def build(self,route):
  args=list(fixture());args[0]['travel_mode']=route['mode']
  return build_plan_a(*args[:5],args[5],[],datetime.now(timezone.utc),routing=route)
 def test_minutes_costs_and_confirmation(self):
  p=self.build(snapshot());travel=p['sections']['timeline'][0]
  self.assertEqual(travel['duration_minutes'],2);self.assertEqual(travel['duration_status'],'route_queried')
  self.assertIsNone(p['sections']['costs']['total_cny'])
  self.assertTrue(any(e['scope']=='routing' for e in p['evidence']))
  p['status']='submitted';p['user_confirmation']={'confirmed':True,'version':1}
  self.assertEqual(PlanEnvelopeV1.model_validate(p).routing.model_dump(),RoutingSnapshot.model_validate(snapshot()).model_dump())
 def test_overbudget_keeps_travel(self):
  p=self.build(snapshot(8000));self.assertFalse(p['sections']['time_check']['fits_time_budget']);self.assertEqual(p['sections']['timeline'][0]['duration_minutes'],134)
 def test_failure_unknown_and_old(self):
  p=self.build(failed_snapshot('walk'));self.assertIsNone(p['sections']['timeline'][0]['duration_minutes'])
  p.pop('routing');self.assertIsNone(PlanEnvelopeV1.model_validate(p).routing)
  self.assertEqual(get_selected_routes(None,{},[],{} )['status'],'mode_required')
 def test_selected_stable_coordinates_and_explicit_return(self):
  class DB:
   def get(self,model,id):return SimpleNamespace(id=id,latitude=31.1,longitude=121.1)
  hotel=dict(id='SIM-H',latitude=31.0,longitude=121.0)
  with patch('app.amap_routes.get_routes',return_value=failed_snapshot('walk')) as provider:
   get_selected_routes(DB(),hotel,[{'id':'SIM-V','latitude':999}],{'travel_mode':'walk','end_anchor':'hotel'})
   points=provider.call_args.args[0]
   self.assertEqual([p['id'] for p in points],['SIM-H','SIM-V','SIM-H']);self.assertEqual(points[1]['latitude'],31.1)
 def test_snapshot_partial_keeps_unknown_segments(self):
  route=snapshot();route['status']='partial';route['legs'].append(dict(from_id='SIM-V',to_id='SIM-H',status='no_route',duration_seconds=None,distance_m=None,transit_lines=[],cost=dict(transit_fare_cny=None,taxi_fare_cny=None,tolls_cny=None),error_code='no_route'))
  args=list(fixture());args[0].update(travel_mode='public_transit',end_anchor='hotel')
  p=build_plan_a(*args[:5],args[5],[],datetime.now(timezone.utc),routing=route)
  self.assertIsNone(p['sections']['time_check']['fits_time_budget'])
 def test_forged_leg_or_minutes_rejected(self):
  p=self.build(snapshot());p['sections']['timeline'][0]['duration_minutes']=1
  with self.assertRaises(ValueError):PlanEnvelopeV1.model_validate(p)
  bad=snapshot();bad['legs'][0]['to_id']='OTHER'
  with self.assertRaises(ValueError):self.build(bad)
if __name__=='__main__':unittest.main()
