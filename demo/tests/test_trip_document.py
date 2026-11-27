import sys,unittest,copy
from pathlib import Path
from datetime import datetime,timezone,timedelta,date
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from test_plan_a_contract import fixture
from app.ai.plan_a import build_plan_a
from app.ai.trip_document import build_trip_document
from app.ai.multi_day import validate_trip_envelope

def trip():
 args=list(fixture());r=args[0];days=[];configs=[]
 for index in range(2):
  a=copy.deepcopy(args);day=str(date.fromisoformat(r['check_in'])+timedelta(days=index));a[0].update(activity_date=day,travel_mode='walk' if index==0 else 'taxi')
  a[2][0]['knowledge'][0]['text']='Different source '+str(index)
  p=build_plan_a(*a[:5],a[5],[],datetime.now(timezone.utc));days.append(dict(activity_date=day,proposal=p));configs.append(dict(activity_date=day,travel_mode=p['requirements']['travel_mode']))
 requirements={k:r[k] for k in ('hotel_id','check_in','check_out','adults')};requirements['days']=configs
 return dict(schema_version='trip-v1',sop_id='A',language='zh',status='awaiting_confirmation',user_confirmation={'confirmed':False,'version':None},requirements=requirements,hotel=copy.deepcopy(days[0]['proposal']['hotel']),hotel_price=copy.deepcopy(days[0]['proposal']['hotel_price']),days=days)
class TripDocumentTests(unittest.TestCase):
 def test_shared_venue_distinct_daily_sources_and_immutable(self):
  content=trip()
  for index,day in enumerate(content['days']):
   day['proposal']['weather']={'status':'available' if index==0 else 'unavailable','forecast_date':day['activity_date']}
   day['proposal']['routing']={'status':'available' if index==0 else 'partial','legs':[]}
  original=copy.deepcopy(content);document=build_trip_document(content)
  self.assertEqual(content,original);self.assertEqual(len(document['stop_cards']),1);self.assertEqual(len(document['stop_cards'][0]['occurrences']),2)
  self.assertEqual(len(document['evidence']),2);self.assertNotEqual(*[document['source_map'][day['activity_date']]['SIM-D'] for day in content['days']])
  self.assertEqual(document['summary']['day_count'],2);self.assertEqual(document['summary']['venue_count'],1)
  self.assertEqual([row['requirements']['travel_mode'] for row in document['timeline']],['walk','taxi'])
  for row,day in zip(document['timeline'],content['days']):
   self.assertEqual(row['weather'],day['proposal']['weather']);self.assertEqual(row['routing'],day['proposal']['routing']);self.assertEqual(row['time_check'],day['proposal']['sections']['time_check'])
  self.assertEqual(document['costs']['hotel_price'],content['hotel_price']);self.assertIsNone(document['costs']['total_cny']);self.assertIsNone(document['costs']['known_mandatory_subtotal_cny'])
  self.assertEqual(document['stop_cards'][0]['cultural_intro'],content['days'][0]['proposal']['sections']['stop_cards'][0]['cultural_intro'])
 def test_exact_source_merge_and_retrieval_provenance(self):
  content=trip();content['days'][1]['proposal']['evidence']=copy.deepcopy(content['days'][0]['proposal']['evidence'])
  document=build_trip_document(content);self.assertEqual(len(document['evidence']),1);self.assertEqual(len(document['evidence'][0]['used_dates']),2);self.assertEqual(len(document['evidence'][0]['retrievals']),2)
 def test_known_mandatory_fee_unknown_quantity_preserved(self):
  content=trip();fee=dict(item_id='ADMISSION',item_type='venue',mandatory=True,amount=10.0,quantity=None,currency='CNY',unit='person',status='quoted',pricing_mode='fixed',subtotal_cny=None,evidence_ids=['SIM-D'])
  content['days'][0]['proposal']['sections']['costs']['items'].append(fee)
  document=build_trip_document(content);item=document['costs']['daily'][0]['mandatory_items'][0]
  self.assertEqual(item['amount'],10.0);self.assertIsNone(item['quantity']);self.assertIsNone(item['subtotal_cny']);self.assertEqual(item['evidence_ids'],['S001']);self.assertIsNone(document['costs']['total_cny'])
 def test_document_validation_and_legacy(self):
  content=trip();validate_trip_envelope(content)
  content['document']=build_trip_document(content);validate_trip_envelope(content)
  content['document']['summary']['day_count']=9
  with self.assertRaises(ValueError):validate_trip_envelope(content)
if __name__=='__main__':unittest.main()
