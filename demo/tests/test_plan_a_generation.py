import sys,json,unittest,copy
from pathlib import Path
from unittest.mock import patch
from langchain_core.runnables import RunnableLambda
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.ai import plan_a_generation as g
DOC=dict(id='D1',venue_id='V1',title='馆介',url='https://example.org/v1',text='介绍剪纸文化。',scope='venue_culture')
CTX=dict(requirements={},candidates=[dict(id='V1',name='馆',knowledge=[DOC])])
COPY=dict(theme='剪纸文化',fit_reason='围绕剪纸兴趣阅读文化介绍。',stop_cards=[dict(venue_id='V1',cultural_intro='资料介绍剪纸文化。',recommendation_reason='回应剪纸兴趣。',activities=[dict(description='阅读提供的资料并思考文化主题。',kind='planning_suggestion',required_service=None,evidence_ids=['D1'])],learning_takeaway='形成对文化主题的理解。',source_ids=['D1'])])
class CopyContracts(unittest.TestCase):
 def call(self,answers,ctx=None):
  calls=[];seq=iter(answers)
  def fake(prompt):calls.append(prompt);return next(seq)
  with patch.object(g,'plan_a_model',RunnableLambda(fake)),patch.object(g,'review_plan_copy',side_effect=lambda value,context:value):
   result=g.generate_plan_a_copy(ctx or CTX)
  return result,calls
 def test_success_and_prompt(self):
  result,calls=self.call([json.dumps(COPY,ensure_ascii=False)])
  self.assertEqual(result,COPY);self.assertEqual(len(calls),1)
  system=calls[0].to_messages()[0].content
  self.assertIn('不为了生动补写',system);self.assertIn('不能输出任何审核通过',system)
 def test_only_one_repair_preserves_context(self):
  result,calls=self.call(['{}',json.dumps(COPY)])
  self.assertEqual(len(calls),2)
  text=calls[1].to_messages()[1].content
  self.assertIn('V1',text);self.assertIn('D1',text);self.assertIn('前次模型输出',text)
 def test_fail_closed(self):
  with self.assertRaises(g.PlanACopyError):self.call(['{}','{}'])
 def test_foreign_source(self):
  value=copy.deepcopy(COPY);value['stop_cards'][0]['source_ids']=['D2']
  with self.assertRaises(g.PlanACopyError):g.validate_plan_a_copy(value,{'V1':{'D1'}},['V1'])
 def test_extra_fields_number_and_service_rejected(self):
  for mutate in [lambda x:x.update(validation='passed'),lambda x:x['stop_cards'][0].update(cultural_intro='停留45分钟。'),lambda x:x['stop_cards'][0]['activities'][0].update(kind='confirmed_service'),lambda x:x['stop_cards'][0].update(venue_id='V2')]:
   value=copy.deepcopy(COPY);mutate(value)
   with self.assertRaises(g.PlanACopyError):g.validate_plan_a_copy(value,{'V1':{'D1'}},['V1'])
 def test_museum_plan_recovers_from_operating_numbers_in_draft_and_review(self):
  venue_id='SHV-994330BB76'
  doc=dict(DOC,id='VCORP-SHV-994330BB76-test',venue_id=venue_id,
           text='上海中华印刷博物馆展示近代印刷发展。2009年正式开馆。')
  context=dict(candidates=[dict(id=venue_id,name='上海中华印刷博物馆',knowledge=[doc])])
  draft=dict(theme='印刷文化',fit_reason='适合喜欢传统印刷的游客。13:00入馆。',stop_cards=[dict(
   venue_id=venue_id,cultural_intro='博物馆于2009年正式开馆。',
   recommendation_reason='了解近代印刷的发展。',learning_takeaway='认识传统印刷技艺。',
   activities=[dict(description='无需支付78元即可参加导览。',kind='planning_suggestion',
                    required_service=None,evidence_ids=[doc['id']])],source_ids=[doc['id']])])
  def review(value,clean_context):
   self.assertEqual(value['fit_reason'],'适合喜欢传统印刷的游客。')
   self.assertEqual(value['stop_cards'][0]['activities'][0]['description'],'参观前核对开放和预约说明。')
   value['stop_cards'][0]['recommendation_reason']='了解近代印刷的发展。导览需30分钟。'
   return value
  with patch.object(g,'plan_a_model',RunnableLambda(lambda prompt:json.dumps(draft))), \
       patch.object(g,'review_plan_copy',side_effect=review) as review_call:
   result=g.generate_plan_a_copy(context)
  review_call.assert_called_once()
  card=result['stop_cards'][0]
  self.assertEqual(card['recommendation_reason'],'了解近代印刷的发展。')
  self.assertEqual(card['cultural_intro'],'博物馆于2009年正式开馆。')
  self.assertEqual(card['source_ids'],[doc['id']])
  self.assertEqual(card['activities'][0]['evidence_ids'],[doc['id']])
 def test_number_cleanup_cannot_bypass_invalid_references_or_markup(self):
  draft=copy.deepcopy(COPY)
  draft['fit_reason']='票价78元。'
  draft['stop_cards'][0]['source_ids']=['unknown']
  with self.assertRaisesRegex(g.PlanACopyError,'source_ownership'):
   self.call([json.dumps(draft),json.dumps(draft)])
  draft['stop_cards'][0]['source_ids']=['D1']
  draft['stop_cards'][0]['activities'][0]['description']='https://example.org/paid 78元。'
  with self.assertRaisesRegex(g.PlanACopyError,'non_plain_copy'):
   self.call([json.dumps(draft),json.dumps(draft)])
 def test_english_cleanup_keeps_historical_years_and_removes_operational_sentences(self):
  draft=dict(theme='Printing history',fit_reason='Visit at 13:00. Learn about lithography.',stop_cards=[dict(
   venue_id='V1',cultural_intro='The museum opened in 2009.',
   recommendation_reason='See how printing evolved. Book a 30-minute tour.',
   learning_takeaway='Compare historic techniques.',source_ids=['D1'],
   activities=[dict(description='The tour costs CNY 78.',kind='planning_suggestion',
                    required_service=None,evidence_ids=['D1'])])])
  result,calls=self.call([json.dumps(draft)],dict(CTX,language='en'))
  self.assertEqual(len(calls),1)
  self.assertEqual(result['fit_reason'],'Learn about lithography.')
  self.assertEqual(result['stop_cards'][0]['cultural_intro'],'The museum opened in 2009.')
  self.assertEqual(result['stop_cards'][0]['recommendation_reason'],'See how printing evolved.')
  self.assertEqual(result['stop_cards'][0]['activities'][0]['description'],
                   'Check opening and booking details before visiting.')
 def test_missing_owned_evidence_never_calls_model(self):
  with patch.object(g,'plan_a_model') as model:
   with self.assertRaises(g.PlanACopyError):g.generate_plan_a_copy(dict(candidates=[dict(id='V1',knowledge=[dict(DOC,venue_id='V2')])]))
   model.invoke.assert_not_called()
 def test_rich_body_budget_2000_accepted_2001_rejected(self):
  value=copy.deepcopy(COPY);card=value['stop_cards'][0]
  card.update(cultural_intro='文'*1600,recommendation_reason='理'*200,learning_takeaway='得'*200)
  card['activities'][0]['description']='阅读资料，记录疑问。'
  self.assertEqual(len(card['activities'][0]['description']),10)
  self.assertEqual(g.validate_plan_a_copy(value,{'V1':{'D1'}},['V1']),value)
  card['learning_takeaway']+='得'
  with self.assertRaisesRegex(g.PlanACopyError,'card_body_length'):g.validate_plan_a_copy(value,{'V1':{'D1'}},['V1'])
 def test_body_budget_repairs_once(self):
  value=copy.deepcopy(COPY);card=value['stop_cards'][0]
  card.update(cultural_intro='文'*1600,recommendation_reason='理'*200,learning_takeaway='得'*201)
  card['activities'][0]['description']='阅读'
  result,calls=self.call([json.dumps(value),json.dumps(COPY)])
  self.assertEqual(result,COPY);self.assertEqual(len(calls),2)
  self.assertIn('card_body_length',calls[1].to_messages()[1].content)
 def test_conflicting_source_identity_rejected(self):
  context=dict(candidates=[dict(id='V1',knowledge=[DOC]),dict(id='V2',knowledge=[dict(DOC,venue_id='V2')])])
  with self.assertRaises(g.PlanACopyError):g._safe_context(context)
 def test_duplicate_json_keys_rejected(self):
  with self.assertRaises(g.PlanACopyError):g._parse('{"theme":"a","theme":"b"}')
if __name__=='__main__':unittest.main()
