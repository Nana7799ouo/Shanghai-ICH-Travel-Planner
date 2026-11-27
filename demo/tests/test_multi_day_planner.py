import sys,unittest,copy
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock,patch
from fastapi import HTTPException
sys.path.insert(0,str(Path(__file__).parents[1]/'backend'))
from app.ai import multi_day as m
class MultiDayTests(unittest.TestCase):
 def setUp(self):
  self.db=MagicMock();self.db.get.return_value=NS(status=1)
  self.r=dict(hotel_id='h',check_in='2026-11-10',check_out='2026-11-12',adults=2,days=[dict(activity_date='2026-11-10',start_time='09:00',return_time='12:00',interests=['tea']),dict(activity_date='2026-11-11',start_time='13:00',return_time='17:00',interests=['art'])])
  self.row=NS(id='s',user_id=1,state={},version=1);m.configure(self.row,self.r,'en',self.db)
 def test_config_retention(self):
  s=copy.deepcopy(self.row.state);s['days'][0]['state']={'status':'unavailable'};s['days'][1]['state']={'status':'unavailable'};self.row.state=s
  r=copy.deepcopy(self.r);r['days'][0]['start_time']='10:00';m.configure(self.row,r,'en',self.db)
  self.assertIsNone(self.row.state['days'][0]['state']);self.assertIsNotNone(self.row.state['days'][1]['state'])
  r['adults']=3;m.configure(self.row,r,'en',self.db);self.assertTrue(all(d['state'] is None for d in self.row.state['days']))
 def test_two_days_generate_failure_and_stale(self):
  with patch.object(m,'build_graph') as graph:
   graph.return_value.invoke.return_value={'status':'unavailable','proposal':None}
   m.generate(self.row,'2026-11-10',NS(version=1,language=None,message=''),self.db)
   first=graph.return_value.invoke.call_args.args[0]['requirements'];self.assertEqual(first['interests'],['tea']);self.assertEqual(first['return_time'],'12:00')
   m.generate(self.row,'2026-11-11',NS(version=2,language=None,message=''),self.db)
   second=graph.return_value.invoke.call_args.args[0]['requirements'];self.assertEqual(second['interests'],['art']);self.assertEqual(second['return_time'],'17:00')
   with self.assertRaises(HTTPException):m.generate(self.row,'2026-11-10',NS(version=1,language=None,message=''),self.db)
  self.db.query.return_value.filter.return_value.first.return_value=None
  with self.assertRaises(HTTPException):m.submit(self.row,NS(version=self.row.version,confirm=True),self.db)
 def test_validation(self):
  for change in [{'days':[self.r['days'][0],self.r['days'][0]]},{'adults':True},{'check_out':'2027-01-01'}]:
   with self.subTest(change=change),self.assertRaises(HTTPException):m.normalize(dict(self.r,**change),self.db)
 def test_message_updates_day_but_locks_shared(self):
  r={k:self.row.state['requirements'][k] for k in m.SHARED};r.update(self.row.state['requirements']['days'][0]);r.update(return_time='14:00',interests=['new'])
  with patch.object(m,'build_graph') as graph:
   graph.return_value.invoke.return_value=dict(status='awaiting_confirmation',requirements=r,proposal={'version':1})
   m.generate(self.row,'2026-11-10',NS(version=1,language=None,message='Change return time'),self.db)
   self.assertEqual(self.row.state['requirements']['days'][0]['return_time'],'14:00')
   self.assertEqual(self.row.state['requirements']['days'][0]['interests'],['new'])
   self.assertEqual(set(graph.return_value.invoke.call_args.args[0]['explicit_requirements']),m.SHARED|{'activity_date'})
   r['hotel_id']='evil';graph.return_value.invoke.return_value=dict(status='awaiting_confirmation',requirements=r,proposal={})
   m.generate(self.row,'2026-11-10',NS(version=2,language=None,message='Change hotel'),self.db)
   self.assertEqual(self.row.state['days'][0]['state']['status'],'awaiting_confirmation')
   self.assertEqual(self.row.state['requirements']['hotel_id'],'h')
 def test_failed_regeneration_retains_previous_draft_and_interests(self):
  day=self.row.state['days'][0]
  day.update(version=4,state=dict(status='awaiting_confirmation',proposal={'version':4}))
  proposed={k:self.row.state['requirements'][k] for k in m.SHARED}
  proposed.update(self.row.state['requirements']['days'][0],interests=['unrelated'])
  with patch.object(m,'build_graph') as graph:
   graph.return_value.invoke.return_value=dict(status='insufficient_evidence',proposal=None,
    requirements=proposed,reply='No matching evidence')
   m.generate(self.row,'2026-11-10',NS(version=1,language=None,message='Change interest to unrelated'),self.db)
  saved=self.row.state['days'][0]
  self.assertEqual(saved['version'],4)
  self.assertEqual(saved['state']['proposal'],{'version':4})
  self.assertEqual(saved['state']['revision_notice'],'No matching evidence')
  self.assertEqual(self.row.state['requirements']['days'][0]['interests'],['tea'])
 def test_idempotent(self):
  existing=NS(id='p');self.db.query.return_value.filter.return_value.first.return_value=existing
  self.assertIs(m.submit(self.row,NS(version=0,confirm=True),self.db),existing);self.db.add.assert_not_called()

class MultiDayDatabaseTests(unittest.TestCase):
 def test_real_envelopes_confirm_ownership_stale_and_legacy(self):
  from sqlalchemy import create_engine
  from sqlalchemy.orm import Session
  from app.database import Base
  from app.models import Hotel,User
  from app.ai.planner import PlanningSession,Plan
  from app.ai.router import create_trip,update_trip,confirm_trip,get,confirm,run,MessageInput,TripUpdate,Confirmation
  from test_plan_a_contract import fixture
  from app.ai.plan_a import build_plan_a
  from datetime import datetime,timezone,timedelta
  engine=create_engine('sqlite://');Base.metadata.create_all(engine)
  with Session(engine) as db:
   db.add(User(id=1,username='multi',password='',name='Test',phone='1',role='user',status=1))
   db.add(Hotel(id='SIM-H',name='模拟酒店',address='模拟地址',longitude=121,latitude=31,status=1));db.commit()
   args=list(fixture());r=args[0];day=m.shanghai_today()+timedelta(days=2)
   config=dict(hotel_id='SIM-H',check_in=str(day),check_out=str(day+timedelta(days=1)),adults=2,days=[dict(activity_date=str(day+timedelta(days=i)),start_time='09:00',return_time='11:00',travel_mode='walk',end_anchor='hotel',radius_km=5,interests=['传统技艺']) for i in range(2)])
   user=NS(id=1);created=create_trip(MessageInput(language='zh',requirements=config),db,user)['data'];sid=created['id'];row=db.get(PlanningSession,sid)
   with self.assertRaises(HTTPException) as error:get(sid,db,NS(id=2))
   self.assertEqual(error.exception.status_code,404)
   with self.assertRaises(HTTPException):update_trip(sid,TripUpdate(version=0,requirements=config),db,user)
   with self.assertRaises(HTTPException):run(row,MessageInput(),db)
   with self.assertRaises(HTTPException):confirm(sid,Confirmation(version=row.version,confirm=True),db,user)
   state=copy.deepcopy(row.state)
   for child,dayconfig in zip(state['days'],state['requirements']['days']):
    req={k:config[k] for k in m.SHARED};req.update(dayconfig);req['duration_minutes']=120
    args[0]=req
    proposal=build_plan_a(*args[:5],args[5],[],datetime.now(timezone.utc),version=1)
    child.update(version=1,state=dict(status='awaiting_confirmation',requirements=req,proposal=proposal,candidates=[]))
   row.state=state;m.refresh(row);db.commit();self.assertEqual(row.state['status'],'awaiting_confirmation')
   with self.assertRaises(HTTPException):confirm_trip(sid,Confirmation(version=row.version-1,confirm=True),db,user)
   version=row.version
   result=confirm_trip(sid,Confirmation(version=version,confirm=True),db,user)['data'];self.assertEqual(result['status'],'submitted')
   again=confirm_trip(sid,Confirmation(version=version,confirm=True),db,user)['data'];self.assertEqual(result['plan_id'],again['plan_id']);self.assertEqual(db.query(Plan).count(),1)
   content=db.query(Plan).one().content;m.validate_trip_envelope(content)
   content['hotel_price']={}
   with self.assertRaises(ValueError):m.validate_trip_envelope(content)
  engine.dispose()
