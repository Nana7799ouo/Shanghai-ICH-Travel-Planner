import copy
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, MagicMock
import sys
sys.path.insert(0, str(Path(__file__).parents[1] / 'backend'))
from app import weather as w

class WeatherTests(unittest.TestCase):
 def setUp(self):
  w._CACHE.clear()
  self.payload=json.loads((Path(__file__).parents[1]/'outputs/verification/weather_20261106/provider_probe.json').read_text(encoding='utf-8-sig'))
  self.hotel={'latitude':31.2,'longitude':121.4}
  self.clock=patch.object(w,'_now',return_value=datetime(2026,11,6,tzinfo=timezone.utc)); self.clock.start(); self.addCleanup(self.clock.stop)
 def get(self, day='2026-11-06', payload=None):
  with patch.object(w,'_fetch',return_value=self.payload if payload is None else payload): return w.get_weather(self.hotel,{'activity_date':day})
 def test_real_fixture(self):
  r=self.get(); self.assertEqual(r['status'],'available'); self.assertEqual(r['daily']['temp_min_c'],13.3); self.assertEqual(r['daily']['precipitation_probability_pct'],0)
 def test_null_zero_and_advice(self):
  for k,v in zip(w.FIELDS,[97,3,36,None,2,42]): self.payload['daily'][k][0]=v
  r=self.get(); self.assertIsNone(r['daily']['precipitation_probability_pct']); self.assertEqual(set(r['advisory_codes']),{'rain','heat','cold','wind','storm','check_before_departure'})
  w._CACHE.clear()
  for k in w.FIELDS: self.payload['daily'][k][0]=None
  self.assertEqual(self.get()['status'],'no_data')
 def test_malformed(self):
  variants=[]
  for field,value in [('timezone','UTC'),('daily_units',{})]:
   p=copy.deepcopy(self.payload); p[field]=value; variants.append(p)
  for field,value in [('weather_code',True),('weather_code',float('nan')),('weather_code',100),('precipitation_probability_max',-1),('precipitation_probability_max',101),('precipitation_sum',3001),('precipitation_sum',-1),('wind_speed_10m_max',501),('temperature_2m_min',40)]:
   p=copy.deepcopy(self.payload); p['daily'][field][0]=value; variants.append(p)
  p=copy.deepcopy(self.payload); p['daily']['weather_code']=[]; variants.append(p)
  for p in variants:
   with self.subTest(p=p): w._CACHE.clear(); self.assertEqual(self.get(payload=p)['status'],'unavailable')
  for dates in [[],['2026-11-07'],['2026-11-06','2026-11-06']]:
   p=copy.deepcopy(self.payload); p['daily']['time']=dates; self.assertEqual(self.get(payload=p)['status'],'no_data')
 def test_bounds_and_locations_no_http(self):
  with patch.object(w,'_fetch') as fetch:
   for d in ['2026-11-05','2026-11-22']: self.assertEqual(w.get_weather(self.hotel,{'activity_date':d})['status'],'out_of_range')
   self.assertEqual(w.get_weather(self.hotel,{})['status'],'missing_date')
   for lat in [None,True,float('nan'),91,'31']:
    self.assertEqual(w.get_weather({'latitude':lat,'longitude':121},{'activity_date':'2026-11-06'})['status'],'invalid_location')
   fetch.assert_not_called()
  self.assertEqual(self.get('2026-11-06')['status'],'available'); self.assertEqual(self.get('2026-11-21')['status'],'available')
 def test_timeout(self):
  with patch.object(w,'_fetch',side_effect=TimeoutError): self.assertEqual(w.get_weather(self.hotel,{'activity_date':'2026-11-06'})['status'],'unavailable')
 def test_cache_copy_basis_expiry(self):
  with patch.object(w,'_fetch',return_value=self.payload) as fetch, patch.object(w.time,'monotonic',return_value=0):
   r=w.get_weather(self.hotel,{'activity_date':'2026-11-06'}); stamp=r['fetched_at']; r['daily']['temp_min_c']=999
   r=w.get_weather(self.hotel,{'activity_date':'2026-11-06'}); self.assertEqual(r['daily']['temp_min_c'],13.3); self.assertEqual(r['fetched_at'],stamp); self.assertEqual(fetch.call_count,1)
   self.assertEqual(w.get_weather(self.hotel,{'check_in':'2026-11-06'})['date_basis'],'check_in'); self.assertEqual(fetch.call_count,2)
  with patch.object(w.time,'monotonic',return_value=1801),patch.object(w,'_fetch',side_effect=TimeoutError): self.assertEqual(w.get_weather(self.hotel,{'activity_date':'2026-11-06'})['status'],'unavailable')
 def test_transport_bounds_and_redirect(self):
  response=MagicMock(); response.__enter__.return_value=response; response.read.return_value=b'x'*131073
  opener=MagicMock(); opener.open.return_value=response
  with patch.object(w,'build_opener',return_value=opener):
   with self.assertRaises(ValueError): w._fetch(w.HOST)
   opener.open.assert_called_once_with(w.HOST,timeout=8); response.read.assert_called_once_with(131073)
  self.assertIsNone(w.NoRedirect().redirect_request(None,None,None,None,None,None))
