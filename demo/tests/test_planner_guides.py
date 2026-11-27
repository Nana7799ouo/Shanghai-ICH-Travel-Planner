import copy,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).parents[1]/'backend'))
from app.ai import guide_stream as stream,guide_cache as cache
from app.ai.planner_guides import guide_attachment,generate_plan_guides,plan_guide_body
from app.ai.plan_a import build_plan_a,PlanEnvelopeV1
from app.ai.trip_document import build_trip_document
from test_plan_a_contract import fixture

def snapshot(venue_id='SIM-V',language='zh',long=False):
 text=('This venue preserves a documented craft tradition. '*350 if long else 'Welcome to this venue.\n\n### Cultural background\nDocumented culture.') if language=='en' else ('文化介绍。'*700 if long else '欢迎来到场馆。\n\n### 文化背景\n有据的文化。')
 answer=text+'[LOCAL-CULTURE]\n\n'+('Would you like to know more?' if language=='en' else '您还想了解什么？')
 doc=dict(id='LOCAL-CULTURE',title='Culture',url='https://example.org/culture',text='Documented culture.',kind='venue_culture',scope='venue_direct',source_type='local',venue_id=venue_id)
 return dict(result=dict(status='answered',answer=answer,citations=[doc],language=language),evidence=[doc])

class PlannerGuideTests(unittest.TestCase):
 def setUp(self):
  with cache._LOCK:cache._CACHE.clear()
 def test_remove_only_bilingual_conversational_framing(self):
  zh='欢迎来到 **场馆**。\n\n**地址**：上海\n\n### 文化背景\n\n文化事实[LOCAL]。\n\n### 活动与参观收获\n\n开放情况需要亲自联系核查。\n\n您如果愿意，我可以再帮您介绍技艺。\n\n您还想了解什么？'
  en='Welcome to **Venue**.\n\n**Address:** Shanghai\n\n### Cultural background\n\nCulture facts[LOCAL].\n\n### Activities and visitor takeaways\n\nContact the venue yourself to verify opening.\n\nMay I ask whether you prefer the collection or a workshop?'
  for raw in [zh,en]:
   body=plan_guide_body(raw)
   self.assertTrue(body.startswith('### '));self.assertIn('[LOCAL]',body)
   self.assertNotIn('欢迎来到',body);self.assertNotIn('Welcome to',body);self.assertNotIn('您还想',body);self.assertNotIn('May I ask',body)
   self.assertIn('核查' if raw==zh else 'Contact the venue',body)
   self.assertEqual(plan_guide_body(body),body)
  practical="### Cultural background\n\nWhy is this craft special? Its cultural meaning is documented[LOCAL].\n\nIf you'd like to join a workshop, contact the venue yourself to verify this[LOCAL]."
  self.assertEqual(plan_guide_body(practical),practical)
  self.assertEqual(plan_guide_body('欢迎来到场馆。\n\n**地址**：上海\n\n正文[LOCAL]。\n\n您还想了解什么？'),'正文[LOCAL]。')
 def test_verbatim_long_bilingual_guide_survives_contract_and_confirmation(self):
  for language in ['zh','en']:
   args=list(fixture());guide=snapshot(language=language,long=True)
   plan=build_plan_a(*args[:5],args[5],[],datetime.now(timezone.utc),language=language,guide_introductions={'SIM-V':guide})
   stop=plan['sections']['stop_cards'][0];self.assertEqual(stop['cultural_intro'],plan_guide_body(guide['result']['answer']));self.assertEqual(stop['guide_introduction']['answer'],guide['result']['answer'])
   self.assertEqual(stop['activities'][0]['kind'],'planning_suggestion')
   plan['status']='submitted';plan['user_confirmation']={'confirmed':True,'version':1}
   self.assertEqual(PlanEnvelopeV1.model_validate(plan).sections.stop_cards[0].guide_introduction.answer,guide['result']['answer'])
   bad=copy.deepcopy(plan);bad['sections']['stop_cards'][0]['guide_introduction']['venue_id']='OTHER'
   with self.assertRaises(ValueError):PlanEnvelopeV1.model_validate(bad)
 def test_no_foreign_source_or_unverified_success(self):
  value=snapshot();value['evidence'][0]['venue_id']='OTHER'
  with self.assertRaises(ValueError):guide_attachment('SIM-V',value,'zh')
  value=snapshot();value['result']['citations']=[]
  with self.assertRaises(ValueError):guide_attachment('SIM-V',value,'zh')
 def test_verified_project_background_with_empty_venue_id_is_accepted(self):
  value=snapshot();source=dict(id='PROJECT-192',venue_id='',project_id='Ⅷ-14',title='Crochet project background',url='https://example.org/crochet',text='General crochet cultural background.',kind='project_culture',scope='general_project_background',source_type='local',related_venue_id='SIM-V',association_basis='verified_classification_project_code')
  value['evidence'].append(source);value['result']['citations'].append(source);value['result']['answer']+=' General project background[PROJECT-192].'
  intro,evidence=guide_attachment('SIM-V',value,'zh')
  project=next(e for e in evidence if e['project_id']=='Ⅷ-14')
  self.assertEqual(project['scope'],'project_background');self.assertEqual(project['venue_id'],'SIM-V')
  self.assertEqual(project['provenance']['association_basis'],'verified_classification_project_code')
  other=copy.deepcopy(value);other['evidence'][-1]['related_venue_id']='OTHER'
  with self.assertRaises(ValueError):guide_attachment('SIM-V',other,'zh')
  unverified=copy.deepcopy(value);unverified['evidence'][-1].pop('association_basis')
  with self.assertRaises(ValueError):guide_attachment('SIM-V',unverified,'zh')
  intro2,evidence2=guide_attachment('SECOND',{**value,'evidence':[{**e,'venue_id':'SECOND'} if e['kind']=='venue_culture' else {**e,'related_venue_id':'SECOND'} for e in value['evidence']]},'zh')
  self.assertNotEqual(intro['citation_map']['PROJECT-192'],intro2['citation_map']['PROJECT-192'])
 def test_vector_project_metadata_is_rebound_only_through_verified_links(self):
  from app.ai import knowledge as k
  source=dict(id='P1',venue_id='',kind='project_culture',text='Background')
  scoped={**source,'scope':'general_project_background','related_venue_id':'SIM-V','association_basis':'verified_classification_project_code'}
  with patch('app.venue_corpus.documents',return_value=[]),patch.object(k,'retrieve',return_value=[source,{**source,'id':'UNVERIFIED'}]),patch.object(k,'_guide_project_context',return_value=[scoped]):
   docs=k._guide_local({'id':'SIM-V','name':'Venue','status':1},'')
  self.assertEqual(len(docs),1);self.assertEqual(docs[0]['related_venue_id'],'SIM-V')
 def test_unavailable_guide_is_explicit_not_old_copy(self):
  args=list(fixture());failure={'result':{'status':'unavailable','answer':'讲解暂未完成，请重试。'},'evidence':[]}
  p=build_plan_a(*args[:5],args[5],[],datetime.now(timezone.utc),guide_introductions={'SIM-V':failure})
  stop=p['sections']['stop_cards'][0]
  self.assertEqual(stop['cultural_intro'],failure['result']['answer']);self.assertEqual(stop['guide_introduction']['status'],'unavailable')
  self.assertEqual(p['claims'][0]['kind'],'unknown')
 def test_multi_day_remaps_sources_and_keeps_one_verbatim_guide(self):
  args=list(fixture());args[0].update(check_in='2026-11-11',check_out='2026-11-13')
  days=[];guide=snapshot()
  for date in ['2026-11-11','2026-11-12']:
   r={**args[0],'activity_date':date};p=build_plan_a(r,*args[1:5],args[5],[],datetime.now(timezone.utc),guide_introductions={'SIM-V':guide})
   days.append(dict(activity_date=date,proposal=p))
  content=dict(requirements=args[0],hotel=args[1],hotel_price=args[3],days=days)
  doc=build_trip_document(content);self.assertEqual(len(doc['stop_cards']),1)
  intro=doc['stop_cards'][0]['guide_introduction'];self.assertEqual(intro['answer'],guide['result']['answer'])
  self.assertTrue(all(value.startswith('S') for value in intro['citation_map'].values()))
  self.assertEqual(set(intro['evidence_ids']),set(intro['citation_map'].values()))
  self.assertTrue(set(intro['evidence_ids'])<={e['id'] for e in doc['evidence']})
 def test_default_page_output_is_reused_by_planner_but_questions_are_not_cached(self):
  v=SimpleNamespace(id='V1',name='Venue',address='Address');guide=snapshot('V1');calls=[]
  def generate(*args,**kwargs):calls.append(args);yield {'type':'complete','result':guide['result']}
  with patch.object(stream.k,'prepare_guide',return_value=(guide['evidence'],{})) as retrieve,patch.object(stream,'guide_events',side_effect=generate):
   page=list(stream.shared_guide_events(v));planned=generate_plan_guides([vars(v)],'zh')
   self.assertEqual(page[-1]['result']['answer'],planned['V1']['result']['answer']);self.assertEqual(len(calls),1);self.assertEqual(retrieve.call_count,1)
   list(stream.shared_guide_events(v,'Specific question','zh'));self.assertEqual(len(calls),2)
   list(stream.shared_guide_events(v,'','en'));self.assertEqual(len(calls),3)
 def test_cache_expiry_and_version_identity(self):
  v=SimpleNamespace(id='V',name='Name',address='A');key=cache.cache_key(v,'zh');cache.write(key,snapshot('V'))
  self.assertIsNotNone(cache.read(key));self.assertNotEqual(key,cache.cache_key(SimpleNamespace(id='V',name='Name',address='B'),'zh'))
  with patch.object(cache.time,'monotonic',return_value=cache.time.monotonic()+1801):self.assertIsNone(cache.read(key))

if __name__=='__main__':unittest.main()
