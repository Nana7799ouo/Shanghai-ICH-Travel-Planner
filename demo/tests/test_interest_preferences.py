import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).parents[1]/'backend'))
from app.ai import planner_retrieval as r
from app.ich_categories import normalize_category_ids
from app.ai.planner_alternatives import check_alternative_routes
from app.ai.multi_day import normalize
from fastapi import HTTPException

def venue(id,km=1,status=1):return dict(id=id,name=id,address='Address',status=status,distance_km=km)
def doc(id,text):return dict(id='D-'+id,venue_id=id,title=id,url='https://example.org/'+id,text=text,kind='venue_culture')

class InterestPreferences(unittest.TestCase):
 def setUp(self):
  self.records={'V1':dict(status='verified',category_ids=['music'],project_codes=[]),'V2':dict(status='verified',category_ids=['crafts'],project_codes=[]),'OUT':dict(status='verified',category_ids=['medicine'],project_codes=[]),'RETIRED':dict(status='verified',category_ids=['medicine'],project_codes=[])}
  self.docs=[doc('V1','传统音乐与江南丝竹。Traditional music.'),doc('V2','绒绣文化。Embroidery craftsmanship.')]
  self.patches=[patch.object(r,'_metadata',return_value=(self.records,{'music':'传统音乐','crafts':'传统技艺','medicine':'传统医药'},self.docs)),patch.object(r,'retrieve',return_value=[]),patch.object(r,'retrieve_web',return_value={'status':'empty','searched':True,'evidence':[]}),patch.object(r,'_guide_project_context',return_value=[]),patch.object(r,'retired_ids',return_value={'RETIRED'})]
  for p in self.patches:p.start()
 def tearDown(self):
  for p in reversed(self.patches):p.stop()
 def venues(self):return [venue('V1'),venue('V2',2),venue('OUT',6),venue('RETIRED',.2),venue('INACTIVE',.1,0)]
 def test_absent_category_returns_nearby_choices_without_fake_plan_or_search(self):
  with patch.object(r,'retrieve_web') as web,patch.object(r,'retrieve') as local:
   result=r.retrieve_planner_venues(self.venues(),['传统舞蹈'],5,interest_category_ids=['dance'])
  self.assertEqual(result['result_code'],'no_interest_match');self.assertEqual(result['candidates'],[]);web.assert_not_called();local.assert_not_called()
  self.assertEqual({g['id'] for g in result['interest_alternatives']},{'music','crafts'})
  self.assertEqual({v['id'] for g in result['interest_alternatives'] for v in g['venues']},{'V1','V2'})
 def test_multiple_categories_union_and_specific_text_refines(self):
  result=r.retrieve_planner_venues(self.venues(),['Traditional music','Traditional craftsmanship'],5,['music','crafts'])
  self.assertEqual({v['id'] for v in result['candidates']},{'V1','V2'})
  result=r.retrieve_planner_venues(self.venues(),['Traditional craftsmanship','Tea'],5,['crafts'])
  self.assertEqual(result['candidates'],[]);self.assertEqual(result['result_code'],'no_interest_match')
 def test_free_text_does_not_fall_back_to_unrelated_documented_venue(self):
  result=r.retrieve_planner_venues(self.venues(),['Tea'],5)
  self.assertEqual(result['candidates'],[]);self.assertEqual(result['result_code'],'no_interest_match')
  self.docs[1]['text']='茶艺文化。Tea ceremony.'
  for interest in ['Tea','茶']:
   result=r.retrieve_planner_venues(self.venues(),[interest],5)
   self.assertEqual([v['id'] for v in result['candidates']],['V2'])
 def test_route_references_are_bounded_and_do_not_claim_unknown_reachable(self):
  alternatives=r.nearby_categories({v['id']:v for v in self.venues() if v['status']==1 and v['distance_km']<=5 and v['id']!='RETIRED'},self.records,{'music':'传统音乐','crafts':'传统技艺'})
  def routes(db,hotel,venues,requirements):return {'status':'available','legs':[{'duration_seconds':300}]} if venues[0]['id']=='V1' else {'status':'unavailable','legs':[]}
  with patch('app.ai.planner_alternatives.get_selected_routes',side_effect=routes) as query:
   result=check_alternative_routes(None,{},alternatives,dict(duration_minutes=60,end_anchor='hotel'),'en')
  self.assertLessEqual(query.call_count,3)
  refs={v['id']:v for group in result for v in group['venues']}
  self.assertEqual(refs['V1']['route_status'],'reachable');self.assertEqual(refs['V1']['travel_minutes'],5)
  self.assertEqual(refs['V2']['route_status'],'unavailable');self.assertIsNone(refs['V2']['travel_minutes'])
  self.assertEqual(result[0]['name'],'Traditional music')
 def test_category_validation_deduplicates_and_rejects_bad_values(self):
  self.assertEqual(normalize_category_ids(['crafts','crafts','music']),['crafts','music'])
  for value in ['crafts',['bogus'],[1],['crafts']*11]:
   with self.assertRaises(ValueError):normalize_category_ids(value)
  db=MagicMock();db.get.return_value=type('Hotel',(),{'status':1})()
  config=dict(hotel_id='H',check_in='2026-11-11',check_out='2026-11-12',adults=2,days=[dict(activity_date='2026-11-11',interests=['传统技艺'],interest_category_ids=['crafts','crafts'])])
  self.assertEqual(normalize(config,db)['days'][0]['interest_category_ids'],['crafts'])
  config['days'][0]['interest_category_ids']=['bogus']
  with self.assertRaises(HTTPException):normalize(config,db)

if __name__=='__main__':unittest.main()
