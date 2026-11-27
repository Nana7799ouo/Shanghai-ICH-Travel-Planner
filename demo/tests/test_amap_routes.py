import sys,json,copy,unittest
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, Lock
from types import SimpleNamespace
from urllib.parse import urlsplit
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).parents[1]/'backend'))
from app import amap_routes as a
class RouteTests(unittest.TestCase):
 def setUp(self):
  a.CACHE.clear(); self.points=[dict(id='h',longitude=121,latitude=31),dict(id='s',longitude=121.1,latitude=31.1)]
  slots=patch.object(a,'REQUEST_STARTS',deque())
  slots.start()
  self.addCleanup(slots.stop)
 def route(self,mode='walk',path=None,extra=None):
  p=path or dict(distance='1000',cost=dict(duration='600',transit_fee='4',tolls='0',taxi='18'))
  data=dict(route=dict(**({'transits':[p]} if mode=='public_transit' else {'paths':[p]}),**(extra or {})))
  with patch.object(a,'_key',return_value='test-secret'),patch.object(a,'_request',side_effect=[dict(locations='121.010000123,31.010000123;121.110000123,31.110000123'),data]) as req:
   r=a.get_routes(self.points,{'travel_mode':mode}); self.assertNotIn('test-secret',json.dumps(r)); return r,req
 def test_modes(self):
  for mode in a.PATHS:
   r,req=self.route(mode);self.assertEqual(r['status'],'available');self.assertEqual(r['legs'][0]['duration_seconds'],600)
   self.assertEqual(req.call_args_list[0].args[1]['coordsys'],'gps')
   self.assertEqual(req.call_args.args[1]['origin'],'121.010000,31.010000')
   if mode=='public_transit':self.assertEqual(r['legs'][0]['cost']['transit_fare_cny'],4);self.assertEqual(req.call_args.args[1]['city1'],'021')
 def test_null_cost(self):
  r,_=self.route('driving',dict(distance='1',cost=dict(duration='2',tolls=[])));self.assertIsNone(r['legs'][0]['cost']['tolls_cny'])
 def test_transit_alternatives_are_not_transfers(self):
  path=dict(distance='2000',cost=dict(duration='600',transit_fee='4'),segments=[dict(bus=dict(buslines=[dict(name='197')])),dict(bus=dict(buslines=[dict(name='189'),dict(name='74')]))])
  r,_=self.route('public_transit',path)
  self.assertEqual(r['legs'][0]['transit_lines'],['197','189 / 74'])
 def test_no_route(self):
  r,_=self.route(path=dict(distance=[],cost={}));self.assertEqual(r['legs'][0]['status'],'no_route')
 def test_cache_copy(self):
  r,_=self.route(); r['legs'][0]['cost']['tolls_cny']=999
  with patch.object(a,'_key',return_value='test-secret'),patch.object(a,'_request') as req:
   r2=a.get_routes(self.points,{'travel_mode':'walk'});req.assert_not_called();self.assertIsNone(r2['legs'][0]['cost']['tolls_cny']);self.assertEqual(r['fetched_at'],r2['fetched_at'])
 def test_validation(self):
  with patch.object(a,'_request') as req:
   self.assertEqual(a.get_routes(self.points,{})['status'],'mode_required')
   self.assertEqual(a.get_routes(self.points*3,{'travel_mode':'walk'})['status'],'invalid_location')
   self.points[0]['latitude']=True;self.assertEqual(a.get_routes(self.points,{'travel_mode':'walk'})['status'],'invalid_location');req.assert_not_called()
 def test_key_errors_conversion(self):
  with patch.object(a,'_key',return_value=None):self.assertEqual(a.get_routes(self.points,{'travel_mode':'walk'})['status'],'missing_key')
  for err in ['invalid_key','quota_exceeded','unavailable']:
   with patch.object(a,'_key',return_value='secret'),patch.object(a,'_request',side_effect=a.ProviderError(err)):
    self.assertEqual(a.get_routes(self.points,{'travel_mode':'walk'})['status'],err)
  with patch.object(a,'_key',return_value='secret'),patch.object(a,'_request',return_value=dict(locations='nan,31;121,31')):
   self.assertEqual(a.get_routes(self.points,{'travel_mode':'walk'})['status'],'invalid_location')
 def test_transport_security(self):
  for info,expected in [('10001','invalid_key'),('10003','quota_exceeded'),('10020','rate_limited'),('untrusted','unavailable')]:
   response=MagicMock();response.__enter__.return_value=response;response.read.return_value=json.dumps(dict(status='0',infocode=info,info='secret')).encode()
   opener=MagicMock();opener.open.return_value=response
   with patch.object(a,'build_opener',return_value=opener):
    with self.assertRaises(a.ProviderError) as caught:a._request('/v5/direction/walking',{},'secret',a.time.monotonic()+10)
    self.assertEqual(caught.exception.code,expected);self.assertLessEqual(opener.open.call_args.kwargs['timeout'],4)
  self.assertIsNone(a.NoRedirect().redirect_request(None,None,None,None,None,None))
  with self.assertRaises(a.ProviderError):a._request('https://evil.example',{},'secret',0)

 def test_long_itinerary_waits_for_next_request_window(self):
  points=[dict(id=f'p{i}',longitude=121+i/100,latitude=31+i/100) for i in range(5)]
  locations=';'.join(f"{p['longitude']},{p['latitude']}" for p in points)
  clock=0
  starts=[]

  def advance(delay):
   nonlocal clock
   clock+=delay

  def open_request(url,**kwargs):
   path=urlsplit(url).path
   starts.append((path,clock))
   data={'locations':locations} if path.endswith('/convert') else {'route':{'paths':[{'distance':'900','cost':{'duration':'120'}}]}}
   response=MagicMock()
   response.__enter__.return_value=response
   response.read.return_value=json.dumps({'status':'1',**data}).encode()
   return response

  with patch.object(a,'time',SimpleNamespace(monotonic=lambda:clock,sleep=advance)), \
       patch.object(a,'_key',return_value='test-secret'), \
       patch.object(a,'build_opener',return_value=SimpleNamespace(open=open_request)):
   routing=a.get_routes(points,{'travel_mode':'walk'})
  self.assertEqual(routing['status'],'available')
  self.assertEqual([leg['to_id'] for leg in routing['legs']],['p1','p2','p3','p4'])
  self.assertEqual(len(starts),5)
  self.assertTrue(starts[0][0].endswith('/convert'))
  self.assertEqual([at for _,at in starts[:3]],[0,0,0])
  self.assertGreaterEqual(starts[3][1]-starts[0][1],1)

 def test_simultaneous_requests_share_three_in_flight_slots(self):
  first_batch=Event()
  fourth=Event()
  release=Event()
  lock=Lock()
  started=0

  def request():
   nonlocal started
   with a._request_slot(a.time.monotonic()+5):
    with lock:
     started+=1
     if started==3:first_batch.set()
     if started==4:fourth.set()
    if not release.wait(4):
     raise AssertionError('Test did not release the route requests')

  with ThreadPoolExecutor(max_workers=4) as pool:
   requests=[pool.submit(request) for _ in range(4)]
   try:
    self.assertTrue(first_batch.wait(3))
    self.assertFalse(fourth.wait(.1))
   finally:
    release.set()
   for future in requests:future.result(timeout=4)
  self.assertTrue(fourth.is_set())

 def test_short_qps_error_retries_only_the_failed_request(self):
  path='/v5/direction/walking'
  deadline=a.time.monotonic()+10
  with patch.object(a,'_request',side_effect=[a.ProviderError('rate_limited','10020'),{'status':'1'}]) as req, \
       patch.object(a.time,'sleep') as sleep:
   self.assertEqual(a._request_with_qps_retry(path,{},'secret',deadline),{'status':'1'})
   self.assertEqual(req.call_count,2)
   self.assertEqual(req.call_args_list[0],req.call_args_list[1])
   sleep.assert_called_once_with(a.REQUEST_WINDOW)
  for infocode,error in [('10003','quota_exceeded'),('10004','rate_limited')]:
   with patch.object(a,'_request',side_effect=a.ProviderError(error,infocode)) as req:
    with self.assertRaises(a.ProviderError):a._request_with_qps_retry(path,{},'secret',deadline)
    req.assert_called_once()

 def test_verified_fare_shapes(self):
  r,_=self.route('taxi',dict(distance='1265',cost=dict(duration='154',tolls='0')),dict(taxi_cost='18'))
  self.assertEqual(r['legs'][0]['cost']['taxi_fare_cny'],18)
  self.assertEqual(r['legs'][0]['cost']['tolls_cny'],0)
  r,_=self.route('public_transit',dict(distance='1555',cost=dict(duration='2660',transit_fee='4.0'),segments=[]))
  self.assertEqual(r['legs'][0]['cost']['transit_fare_cny'],4)
