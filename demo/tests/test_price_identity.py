import sys,json,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from datetime import date,timedelta
sys.path.insert(0,str(Path(__file__).parents[1]/'backend'))
from app import prices
ROOT=Path(__file__).parent/'fixtures'
def fixture():
 start=str(date.today()+timedelta(days=1));end=str(date.today()+timedelta(days=2))
 raw=(ROOT/'price_identity.json').read_text(encoding='utf-8').replace('DATE',start).replace('END',end)
 return json.loads(raw)
class IdentityPriceTests(unittest.IsolatedAsyncioTestCase):
 async def test_confirmed_nonbookable_response(self):
  detail=fixture()['detail']
  rates=fixture()['rates']
  class Response:
   status_code=200;text=''
   def __init__(self,p):self.p=p
   def json(self):return self.p
  class Client:
   def __init__(self,*a,**k):pass
   async def __aenter__(self):return self
   async def __aexit__(self,*a):pass
   async def post(self,url,**kw):return Response(detail if url.endswith('queryHotelDetail') else rates)
   async def get(self,*a,**k):return Response(dict(code=0,data=123))
  with patch.object(prices.httpx,'AsyncClient',Client):
   r=await prices.query_prices(SimpleNamespace(id='JJ60197'),date.today()+timedelta(days=1),date.today()+timedelta(days=2),2)
  self.assertEqual(r['reason_code'],'no_bookable_rates');self.assertEqual(r['rooms'],[]);self.assertFalse(r['occupancy_queries']['partial']);self.assertEqual(r['occupancy_queries']['failed'],0)
 def test_stale_prices_remain_excluded(self):
  p=fixture()['rates'];p['_check_in']=str(date.today()+timedelta(days=1));p['_check_out']=str(date.today()+timedelta(days=2))
  self.assertEqual(prices.parse_rooms(p,'JJ60197',2,'https://example.org',1),[])
  from copy import deepcopy
  valid=deepcopy(p['data'][0]['rate'][0]);valid.update(bookingType='0',cantBookingDate=[])
  p['data'][0]['rate'].append(valid)
  parsed=prices.parse_rooms(p,'JJ60197',2,'https://example.org',1)
  self.assertEqual(len(parsed),1);self.assertEqual(parsed[0]['price'],119.0)
