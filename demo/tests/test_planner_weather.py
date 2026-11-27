import sys,unittest,copy
from pathlib import Path
from datetime import datetime,timezone,timedelta
from unittest.mock import patch,AsyncMock
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from test_plan_a_contract import fixture
from app.ai.plan_a import build_plan_a,PlanEnvelopeV1
from app.ai.planner import PlanningSession,Plan
from app.ai.router import run,confirm,MessageInput,Confirmation
from app.models import Hotel
from app.database import Base
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

def snapshot(r):
 return dict(status='available',forecast_date=r.get('activity_date') or r['check_in'],date_basis='activity_date' if r.get('activity_date') else 'check_in',timezone='Asia/Shanghai',location=dict(latitude=31.0,longitude=121.0,basis='hotel_area'),fetched_at='2026-11-06T00:00:00Z',source_name='Open-Meteo',source_url='https://open-meteo.com/',daily=dict(weather_code=3,temp_min_c=10.0,temp_max_c=18.0,precipitation_probability_pct=30.0,precipitation_mm=1.0,wind_max_kmh=12.0),advisory_codes=[])
class PlannerWeather(unittest.TestCase):
 def test_old_snapshot_and_cross_checks(self):
  args=list(fixture());args[1].update(latitude=31.0,longitude=121.0)
  proposal=build_plan_a(*args[:5],args[5],[],datetime.now(timezone.utc),weather=snapshot(args[0]))
  partial=snapshot(args[0]);partial['daily']['temp_min_c']=None;partial['daily']['weather_code']=None
  partialplan=build_plan_a(*args[:5],args[5],[],datetime.now(timezone.utc),weather=partial)
  self.assertIsNone(PlanEnvelopeV1.model_validate(partialplan).weather.daily.temp_min_c)
  old=copy.deepcopy(proposal);old.pop('weather');self.assertIsNone(PlanEnvelopeV1.model_validate(old).weather)
  for mutate in [lambda w:w.update(forecast_date='2000-01-01'),lambda w:w['location'].update(latitude=32.0),lambda w:w['daily'].update(precipitation_probability_pct=101.0),lambda w:w['daily'].update(weather_code='3'),lambda w:w['daily'].update(wind_max_kmh=True)]:
   bad=copy.deepcopy(proposal);mutate(bad['weather'])
   with self.assertRaises(ValueError):PlanEnvelopeV1.model_validate(bad)
 def test_graph_failure_date_change_and_confirm(self):
  engine=create_engine('sqlite://');Base.metadata.create_all(engine);r,h,v,price,citations,copytext=fixture()
  with Session(engine) as db:
   db.add(Hotel(id=h['id'],name=h['name'],address=h['address'],latitude=31,longitude=121,status=1));db.commit()
   row=PlanningSession(id='WEATHER-S',user_id=1,state={},version=0);db.add(row)
   revised=dict(r,activity_date=r['check_out'])
   from app import weather as provider
   payload={'timezone':'Asia/Shanghai','daily_units':dict(time='iso8601',**provider.UNITS),'daily':{'time':[r['check_out']],**{key:[None if key in ('weather_code','temperature_2m_min') else 15] for key in provider.FIELDS}}}
   provider._CACHE.clear()
   with patch('app.ai.planner.generate_plan_guides',side_effect=lambda venues,language:{v['id']:{'result':{'status':'unavailable','answer':'Guide unavailable in offline test.'},'evidence':[]} for v in venues}),patch('app.ai.planner.extract_message',return_value={}),patch('app.ai.planner.retrieve_planner_venues',return_value=dict(candidates=v,citations=citations,venue_retrieval=[])),patch('app.prices.query_prices',new=AsyncMock(return_value=price)),patch('app.ai.planner.generate_plan_a_copy',return_value=copytext),patch('app.weather._fetch',side_effect=[TimeoutError('timeout'),payload]) as weather:
    first=run(row,MessageInput(requirements=r),db)['data'];self.assertEqual(first['status'],'awaiting_confirmation');self.assertEqual(first['proposal']['weather']['status'],'unavailable')
    second=run(row,MessageInput(requirements={'activity_date':r['check_out']}),db)['data'];self.assertEqual(weather.call_count,2)
    self.assertEqual(second['proposal']['weather']['forecast_date'],r['check_out'])
    self.assertIsNone(second['proposal']['weather']['daily']['temp_min_c'])
    self.assertEqual(second['proposal']['weather']['date_basis'],'activity_date')
   result=confirm('WEATHER-S',Confirmation(confirm=True,version=2),db,SimpleNamespace(id=1))['data']
   self.assertEqual(result['proposal']['weather'],second['proposal']['weather'])
  engine.dispose()
if __name__=='__main__':unittest.main()
