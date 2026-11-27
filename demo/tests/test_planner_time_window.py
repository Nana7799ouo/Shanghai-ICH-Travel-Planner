import sys,unittest,copy
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from test_plan_a_contract import fixture
from app.ai.planner import validate_requirements
from app.ai.plan_a import build_plan_a,PlanEnvelopeV1,time_window_minutes
class TimeWindowTests(unittest.TestCase):
 def test_authoritative_interval(self):
  r=fixture()[0];r.update(start_time='09:15',return_time='17:45',duration_minutes=999)
  missing,errors=validate_requirements(r)
  self.assertEqual((missing,errors),([],[]));self.assertEqual(r['duration_minutes'],510);self.assertEqual(r['end_anchor'],'hotel')
 def test_invalid_and_missing_start(self):
  for start,end in [('23:00','01:00'),('09:00','09:00'),('09:00','09:20'),('24:00','25:00'),('9:00','10:00')]:
   with self.assertRaises(ValueError):time_window_minutes(start,end)
  r=fixture()[0];r.update(return_time='17:00');missing,errors=validate_requirements(r)
  self.assertIn('start_time',missing);self.assertTrue(errors)
 def test_full_build_and_confirm_old_compatible(self):
  args=list(fixture());args[0].update(start_time='10:00',return_time='11:00',duration_minutes=999,end_anchor='last_venue')
  p=build_plan_a(*args[:5],args[5],[],datetime.now(timezone.utc))
  self.assertEqual(p['requirements']['duration_minutes'],60);self.assertEqual(p['sections']['trip_conditions']['return_time'],'11:00')
  self.assertIsNone(p['sections']['time_check']['fits_time_budget'])
  bad=copy.deepcopy(p);bad['requirements']['duration_minutes']=999
  with self.assertRaises(ValueError):PlanEnvelopeV1.model_validate(bad)
  oldargs=list(fixture());old=build_plan_a(*oldargs[:5],oldargs[5],[],datetime.now(timezone.utc));old['sections']['trip_conditions'].pop('return_time');old['status']='submitted';old['user_confirmation']={'confirmed':True,'version':1}
  self.assertIsNone(PlanEnvelopeV1.model_validate(old).sections.trip_conditions.return_time)
if __name__=='__main__':unittest.main()
