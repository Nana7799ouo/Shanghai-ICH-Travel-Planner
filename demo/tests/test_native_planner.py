import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.ai import plan_a_generation as g
from app.ai.planner_retrieval import _score
from app.ai.planner import build_graph

def sample():
 return dict(theme='Heritage reading',fit_reason='Explore the supplied evidence.',stop_cards=[dict(venue_id='V1',cultural_intro=' '.join(['Traditional craftsmanship connects materials with cultural knowledge.']*8),recommendation_reason='Matches your stated interests.',learning_takeaway='Consider how craft knowledge is passed on.',activities=[dict(description='Read the supplied source and record questions.',kind='planning_suggestion',required_service=None,evidence_ids=['D1'])],source_ids=['D1'])])
class NativePlanner(unittest.TestCase):
 def validate(self,value):return g.validate_plan_a_copy(value,{'V1':{'D1'}},['V1'],'en')
 def test_english_lengths_and_chinese_regression(self):
  value=sample();self.assertGreater(len(value['stop_cards'][0]['cultural_intro']),150);self.validate(value)
  g.validate_plan_a_copy(value,{'V1':{'D1'}},['V1'])
  value['stop_cards'][0]['cultural_intro']=' '.join(['word']*901)
  with self.assertRaises(g.PlanACopyError):self.validate(value)
 def test_owned_numbers_and_sources(self):
  for text in ['Spend 45 minutes reading.','Admission costs 25 yuan.','Pay $25.','Start at 10:30.']:
   value=sample();value['stop_cards'][0]['learning_takeaway']=text
   with self.assertRaises(g.PlanACopyError):self.validate(value)
  value=sample();value['stop_cards'][0]['source_ids']=['FOREIGN']
  with self.assertRaises(g.PlanACopyError):self.validate(value)
 def test_interest_scoring_and_word_boundaries(self):
  from app.ai import bilingual
  def display(kind,id,*args):return {'name':{'L':'Lacquerware museum','E':'Embroidery museum','N':'Other museum'}[id]}
  with patch.object(bilingual,'resource_display',side_effect=display),patch.object(bilingual,'localize_evidence',return_value=[]):
   for interest,id in [('lacquerware','L'),('embroidery','E')]:
    matching=_score({'id':id,'name':'馆'},'I am interested in '+interest,{}, {},[])[0]
    unrelated=_score({'id':'N','name':'馆'},'I am interested in '+interest,{}, {},[])[0]
    self.assertGreater(matching,unrelated)
   self.assertEqual(_score({'id':'L','name':'馆'},'ware',{}, {},[])[0],0)
 def test_full_english_proposal_and_confirmation_roundtrip(self):
  from test_plan_a_contract import fixture
  from app.ai.plan_a import build_plan_a,PlanEnvelopeV1
  from datetime import datetime,timezone
  args=list(fixture());card=args[5]['stop_cards'][0]
  card.update(cultural_intro=' '.join(['Traditional craftsmanship connects materials with cultural knowledge.']*8),recommendation_reason='Matches your interests.',learning_takeaway='Reflect on cultural transmission.')
  proposal=build_plan_a(*args[:5],args[5],[],datetime.now(timezone.utc),language='en')
  self.assertEqual(proposal['language'],'en')
  self.assertGreater(len(proposal['sections']['stop_cards'][0]['cultural_intro']),150)
  confirmed=copy.deepcopy(proposal);confirmed['status']='submitted';confirmed['user_confirmation']={'confirmed':True,'version':1}
  confirmed=PlanEnvelopeV1.model_validate(confirmed).model_dump()
  for key in ['requirements','hotel_price','hotel','venues','citations']:
   self.assertEqual(confirmed[key],proposal[key])
  bad=copy.deepcopy(proposal);bad['sections']['stop_cards'][0]['cultural_intro']=' '.join(['word']*1101)
  with self.assertRaises(ValueError):PlanEnvelopeV1.model_validate(bad)
  bad=copy.deepcopy(proposal);bad['sections']['stop_cards'][0]['cultural_intro']='文'*2601;bad['language']='zh'
  with self.assertRaises(ValueError):PlanEnvelopeV1.model_validate(bad)
 def test_english_followup_preserves_language(self):
  class DB:
   def query(self,*a):return self
   def filter(self,*a):return self
   def all(self):return []
  state=build_graph(DB()).invoke(dict(language='en',message='',requirements={}))
  self.assertEqual(state['language'],'en');self.assertTrue(state['reply'].startswith('Please provide'));self.assertIsNone(state['proposal'])
if __name__=='__main__':unittest.main()
