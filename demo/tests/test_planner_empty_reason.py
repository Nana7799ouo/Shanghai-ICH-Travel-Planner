import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.ai.planner_retrieval import empty_result_reason,retrieval_reply,_score,_metadata
class EmptyReasonTests(unittest.TestCase):
 def classify(self,score=0,verified=True,local='empty',web='empty',searched=True,extra=False):
  venues={'V':{}};records={'V':{'status':'verified' if verified else 'unknown'}}
  if extra:venues['UNCHECKED']={};records['UNCHECKED']={'status':'verified'}
  return empty_result_reason(venues,records,{id:(score,[]) for id in venues},local,[{'web':web,'searched':searched}],['V'])
 def test_no_venue(self):self.assertEqual(empty_result_reason({}, {}, {},'not_run',[],[]),'no_venues_in_radius')
 def test_completed_verified_no_interest(self):self.assertEqual(self.classify(),'no_interest_match')
 def test_matching_without_evidence(self):self.assertEqual(self.classify(score=1),'evidence_not_obtained')
 def test_failure_never_proves_absence(self):
  for kwargs in [dict(local='timeout'),dict(web='timeout'),dict(web='error'),dict(web='empty',searched=False)]:
   self.assertEqual(self.classify(**kwargs),'retrieval_failed')
 def test_unknown_and_unchecked_not_no_interest(self):
  self.assertEqual(self.classify(verified=False),'evidence_not_obtained');self.assertEqual(self.classify(extra=True),'evidence_not_obtained')
 def test_reported_tea_case(self):
  id='SHV-72AB56789E';records,taxonomy,docs=_metadata()
  venue={'id':id,'name':'陆行中学南校江南丝竹传承点'}
  score=_score(venue,'Tea',records,taxonomy,docs)
  self.assertEqual(score[0],0)
  self.assertEqual(empty_result_reason({id:venue},records,{id:score},'empty',[{'web':'empty','searched':True}],[id]),'no_interest_match')
 def test_deterministic_localized_messages(self):
  for code in ['no_venues_in_radius','no_interest_match','evidence_not_obtained','retrieval_failed']:
   en=retrieval_reply(code,{'radius_km':5,'interests':['Tea']},'en');zh=retrieval_reply(code,{'radius_km':5,'interests':['Tea']},'zh')
   self.assertFalse(any('\u4e00'<=c<='\u9fff' for c in en));self.assertTrue(any('\u4e00'<=c<='\u9fff' for c in zh))
  self.assertIn('currently catalogued',retrieval_reply('no_interest_match',{'radius_km':5,'interests':['Tea']},'en'))
if __name__=='__main__':unittest.main()
