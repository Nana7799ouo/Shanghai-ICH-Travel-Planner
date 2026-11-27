import sys,unittest,copy
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parents[1]/'backend'))
from app.amap_routes import _parse
from app.ai.plan_presentation import plan_title,departure_checks
from app.ai.planner_routing import RoutingSnapshot,localize_route_names
from app.ai import plan_a_generation as g
from test_plan_a_generation import COPY,CTX

class PlannerOutputTests(unittest.TestCase):
 def test_title_dates_day_interests_unique_and_input_unchanged(self):
  r=dict(check_in='2026-11-11',check_out='2026-11-13',interests=['茶艺'],days=[dict(interests=['茶艺','戏剧'])]);before=copy.deepcopy(r)
  self.assertEqual(plan_title(r),'11.11-11.13茶艺、戏剧非遗旅行策划书');self.assertEqual(r,before)
  self.assertEqual(plan_title(dict(check_in='2026-12-31',check_out='2027-01-02',interests=['Tea'])),'2026.12.31-2027.1.2Tea非遗旅行策划书')
  self.assertEqual(plan_title(dict(check_in='2026-11-11',check_out='2026-11-13',interests=['Tea','Theatre']),'en'),'11.11-11.13 Tea, Theatre | Heritage travel plan')
 def test_walk_transfer_options_and_missing_numbers(self):
  path=dict(distance='2500',cost=dict(duration='1800',transit_fee='4'),segments=[dict(walking=dict(distance='300',duration='240'),bus=dict(buslines=[dict(name='L1',departure_stop={'name':'A'},arrival_stop={'name':'B'},distance='1000',duration='600',via_num='2'),dict(name='L1 alternative')])),dict(walking=dict(distance='80'),bus=dict(buslines=[dict(name='L2',departure_stop={'name':'B2'},arrival_stop={'name':'C'},distance='1000',duration='600')])),dict(walking=dict(distance='120',duration='180'))])
  result=_parse({'route':{'transits':[path]}},'public_transit');steps=result['steps']
  self.assertEqual([s['kind'] for s in steps],['walk','transit','walk','transit','walk'])
  self.assertEqual(steps[1]['alternatives'],['L1 alternative']);self.assertEqual(steps[1]['stop_count'],3)
  self.assertEqual(steps[2]['distance_m'],80);self.assertIsNone(steps[2]['duration_seconds'])
  self.assertEqual(steps[3]['from_name'],'B2');self.assertEqual(result['duration_seconds'],1800)
 def test_local_english_corpus_survives_workshop_name(self):
  context=copy.deepcopy(CTX);context['candidates'][0]['id']='SHV-8762613D4E'
  doc=context['candidates'][0]['knowledge'][0];doc.update(id='VCORP-test',venue_id='SHV-8762613D4E',text='The Bimo Workshop relocated in 2022 and expanded its displays.',source_type='local',provenance={'user_supplied_corpus':True})
  clean,allowed,ids=g._safe_context(context)
  self.assertIn('relocated',next(e for e in clean['candidates'][0]['evidence'] if e['id']=='VCORP-test')['text'])
 def test_english_prose_rejects_chinese_and_foreign_activity_sources(self):
  value=copy.deepcopy(COPY)
  with self.assertRaisesRegex(g.PlanACopyError,'english_language'):g.validate_plan_a_copy(value,{'V1':{'D1'}},['V1'],'en')
  value['stop_cards'][0]['activities'][0]['evidence_ids']=['foreign']
  with self.assertRaisesRegex(g.PlanACopyError,'activity_source_ownership'):g.validate_plan_a_copy(value,{'V1':{'D1'}},['V1'])
 def test_compact_checks_retain_schedule_exception(self):
  with patch('app.venue_operations.public_information',return_value={'schedule_note':'Closed on this date.'}):
   checks=departure_checks([dict(id='V',name='Venue')],dict(activity_date='2026-11-11',start_time='09:00',travel_mode='walk',end_anchor='hotel'),'en')
  self.assertEqual(len(checks),4);self.assertIn('Closed on this date.',checks[-1])
 def test_source_reviewer_can_correct_but_cannot_bypass_ownership(self):
  import json
  from langchain_core.runnables import RunnableLambda
  corrected=copy.deepcopy(COPY);corrected['stop_cards'][0]['cultural_intro']='资料只列周二至周日开放，周一需要联系核查。'
  with patch.object(g,'plan_a_review_model',RunnableLambda(lambda prompt:json.dumps({'ok':False,'corrected_copy':corrected},ensure_ascii=False))):
   value=g.review_plan_copy(COPY,{})
  self.assertEqual(value,corrected)
  value['stop_cards'][0]['source_ids']=['foreign']
  with self.assertRaises(g.PlanACopyError):g.validate_plan_a_copy(value,{'V1':{'D1'}},['V1'])
 def test_english_route_names_keep_numeric_snapshot_unchanged(self):
  from test_planner_routing import snapshot
  route=snapshot();leg=route['legs'][0];leg.update(transit_lines=['一号线'],steps=[dict(kind='transit',name='一号线',from_name='甲站',to_name='乙站',distance_m=600.0,duration_seconds=120.0)])
  with patch('app.ai.translation.translate',return_value=['Line One','A Station','B Station']):
   localized=localize_route_names(route,'en')
  self.assertEqual(localized['legs'][0]['names_en']['甲站'],'A Station')
  self.assertEqual(localized['legs'][0]['duration_seconds'],leg['duration_seconds'])
  self.assertEqual(localized['legs'][0]['steps'][0]['distance_m'],600)
  self.assertNotIn('names_en',leg)

if __name__=='__main__':unittest.main()
