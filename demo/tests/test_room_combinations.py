import unittest,sys,asyncio,csv
from pathlib import Path
from datetime import date,timedelta
from types import SimpleNamespace
from unittest.mock import patch
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.prices import parse_rooms,query_prices
from app.room_combinations import room_options,build_combinations
from app.database import DEMO_ROOT

def raw(code,capacity,price=100,**extra):
    return dict(name=code,price=price,currency='CNY',price_scope='每间一晚参考价；税费与结算价以官网为准',source_url='https://example.org/quote',conditions=dict(room_type_code=code,rate_code=extra.pop('rate','R'),maximum_guests=capacity,quoted_occupancy=extra.pop('occupancy',None),**extra))

class CombinationTests(unittest.TestCase):
    def test_three_people_single_double_and_two_double_and_triple(self):
        options=room_options([raw('S',1,90),raw('D',2,130),raw('T',3,200)])
        combinations=build_combinations(options,3)
        shapes={tuple(sorted((a['room_type_code'],a['adults']) for a in c['allocations'])) for c in combinations}
        self.assertIn((('D',2),('S',1)),shapes);self.assertIn((('D',1),('D',2)),shapes);self.assertIn((('T',3),),shapes)
        for c in combinations:
            self.assertEqual(sum(a['adults'] for a in c['allocations']),3)
            self.assertTrue(all(1<=a['adults']<=a['capacity'] and a['quantity']==1 for a in c['allocations']))
            self.assertFalse(c['selected']);self.assertEqual(c['inventory_status'],'unverified')
    def test_unknown_capacity_no_combo_and_decimal_sum(self):
        self.assertEqual(build_combinations(room_options([raw('U',None)]),3),[])
        combos=build_combinations(room_options([raw('S',1,.1),raw('D',2,.2)]),3)
        chosen=next(c for c in combos if {a['room_type_code'] for a in c['allocations']}=={'S','D'})
        self.assertEqual(chosen['display_price_sum'],.3)
    def test_inventory_limit_shared_between_rates_and_unknown_inventory_not_promised(self):
        options=room_options([raw('D',2,100,inventory_limit=1),raw('D',2,120,rate='B',inventory_limit=1)])
        self.assertEqual(build_combinations(options,3),[])
        self.assertTrue(build_combinations(room_options([raw('D',2)]),3))
    def test_quoted_occupancy_and_unit_currency_are_never_mixed(self):
        options=room_options([raw('D',2,100,occupancy=2)])
        self.assertEqual(build_combinations(options,3),[])
        r=raw('S',1,100);r['price_scope']='多晚口径未知'
        c=build_combinations(room_options([r]),3)[0]
        self.assertIsNone(c['stay_total']);self.assertEqual(c['display_price_sum'],300)
        eur=raw('E',1,100);eur['currency']='EUR'
        for combo in build_combinations(room_options([r,raw('D',2),eur]),3):
            self.assertEqual(len({(a['currency'],a['quote_unit']) for a in combo['allocations']}),1)
    def test_parser_retains_small_options_and_rate_capacity_and_soldout(self):
        rates=[dict(roomRateCode='R',sellingRate=100,maxAmount=2,liveRule=dict(arriveDateTimeStr='2030-01-01',leaveDateTimeStr='2030-01-02'))]
        p=dict(success=True,data=[dict(innId='H',roomTypeCode='D',maxCheckIn=3,rate=rates)],_check_in='2030-01-01',_check_out='2030-01-02')
        parsed=parse_rooms(p,'H',3,'https://example.org',1)
        self.assertEqual(parsed[0]['conditions']['maximum_guests'],2)
        self.assertEqual(parse_rooms(p,'H',3,'https://example.org',1,quoted_occupancy=3),[])
        rates[0]['bookingType']=2;self.assertEqual(parse_rooms(p,'H',3,'https://example.org',1),[])
    def test_eight_person_computation_bounded(self):
        combos=build_combinations(room_options([raw('R'+str(i),1+i%4,100+i,occupancy=n) for i in range(16) for n in range(1,1+i%4+1)]),8)
        self.assertTrue(combos);self.assertLessEqual(len(combos),24)
        self.assertTrue(all(sum(a['adults'] for a in c['allocations'])==8 for c in combos))

class QueryTests(unittest.IsolatedAsyncioTestCase):
    async def test_multiprice_fetches_each_actual_occupancy_with_bounded_concurrency(self):
        with (DEMO_ROOT/'data/source/hotels_clean.csv').open(encoding='utf-8-sig') as f: hotel=next(csv.DictReader(f))
        check_in=date.today()+timedelta(days=4);check_out=check_in+timedelta(days=1)
        calls=[];active=0;peak=0;multi=True;blocked=set()
        class Client:
            def __init__(self,**kwargs):pass
            async def __aenter__(self):return self
            async def __aexit__(self,*args):pass
            async def get(self,url):return httpx.Response(200,json=dict(code=0,data=123))
            async def post(self,url,json,**kwargs):
                nonlocal active,peak
                if url.endswith('queryHotelDetail'):return httpx.Response(200,json=dict(success=True,data=dict(hotel=dict(innId=hotel['id'],innName=hotel['name']),multiPrice=multi)))
                occupancy=(json.get('adultAndChildParam') or {}).get('adults');calls.append((json.get('rooms'),occupancy));active+=1;peak=max(peak,active)
                await asyncio.sleep(.001);active-=1
                if occupancy in blocked:return httpx.Response(403,json={})
                rate=dict(roomRateCode='R',sellingRate=100+(occupancy or 1),maxAmount=2,liveRule=dict(arriveDateTimeStr=str(check_in),leaveDateTimeStr=str(check_out)))
                return httpx.Response(200,json=dict(success=True,data=[dict(innId=hotel['id'],roomTypeCode='D',maxCheckIn=2,rate=[rate])]))
        with patch('app.prices.httpx.AsyncClient',Client):result=await query_prices(SimpleNamespace(id=hotel['id']),check_in,check_out,8)
        self.assertEqual(sorted(calls),[(1,n) for n in range(1,9)]);self.assertLessEqual(peak,3)
        self.assertTrue(result['combinations']);self.assertTrue(all(o['quoted_occupancy'] in (1,2) for o in result['room_options']))
        self.assertEqual(result['occupancy_queries']['timed_out'],0)
        from urllib.parse import urlparse,parse_qs
        for option in result['room_options']:
            self.assertEqual(parse_qs(urlparse(option['source_url']).query)['extend'],[f"1,{option['quoted_occupancy']},0,0,0,0"])
        blocked={2};calls.clear()
        with patch('app.prices.httpx.AsyncClient',Client):partial=await query_prices(SimpleNamespace(id=hotel['id']),check_in,check_out,3)
        self.assertEqual(partial['status'],'available');self.assertTrue(partial['occupancy_queries']['partial']);self.assertIn('不完整',partial['message'])
        multi=False;blocked=set();calls.clear()
        with patch('app.prices.httpx.AsyncClient',Client):public=await query_prices(SimpleNamespace(id=hotel['id']),check_in,check_out,3)
        self.assertEqual(calls,[(None,None)]);self.assertTrue(public['combinations'])
        self.assertEqual(parse_qs(urlparse(public['room_options'][0]['source_url']).query)['extend'],['1,1,0,0,0,0'])

if __name__=='__main__':unittest.main()
