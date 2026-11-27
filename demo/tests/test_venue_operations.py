"""Offline tests: reviewed scope, unknowns, exact-ID grounding and paid tickets."""
import sys,unittest,json,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from import_venue_operations import normalize_row
from app import venue_operations as ops
from app.ai import knowledge as guide
from app.ai import plan_a
from langchain_core.runnables import RunnableLambda

def row(**cells):
    values={'B':'具体收费状况咨询景区官方','G':'具体收费状况咨询景区官方','O':'未查到可靠具体时段'}
    values.update(cells)
    return normalize_row(values)

class VisitorFactsTests(unittest.TestCase):
    def test_zero_does_not_override_historical_or_restricted_status(self):
        historical=row(B='历史免费展览（现价未明）',C='0',D='2023年展览免费；现价未确认。',G='收费（公开参考价）',H='40',I='套餐已过期。')
        self.assertEqual(historical['admission']['status'],'historical')
        self.assertEqual(historical['activities']['status'],'historical')
        self.assertNotIn('amount_cny',historical['admission'])
        self.assertIn(ops.CONTACT,historical['admission']['summary'])
        self.assertEqual(row(B='免费参观（有明确依据）',C='0',D='资料较早，仅证明当时免费')['admission']['status'],'historical')
        self.assertEqual(row(B='查到免费展览（限项目）',C='0')['admission']['status'],'restricted')

    def test_fee_units_and_unknowns(self):
        paid=row(B='收费（公开参考价）',C='98',D='成人98元；学生82元。')
        self.assertEqual(paid['admission']['amount_cny'],98)
        self.assertEqual(paid['admission']['unit'],'person')
        self.assertIn('学生82元',paid['admission']['details'])
        self.assertNotIn('amount_cny',row()['admission'])
        for key in ('admission','activities','opening'):self.assertIn(ops.CONTACT,row()[key]['summary'])

    def test_parent_hours_are_not_venue_hours(self):
        value=row(O='仅查到所在中心/景区时段',P='中心09:00–20:00')
        self.assertEqual(value['opening']['status'],'parent_only')
        self.assertNotIn('09:00',value['opening']['summary'])
        self.assertIn('09:00',value['opening']['details'])
        self.assertIn(ops.CONTACT,value['opening']['summary'])
        value=row(O='查到公开开放时段',P='周二至周日09:00–16:00',Q='周一闭馆')
        self.assertIn('周一闭馆',value['opening']['details'])
        self.assertIn('Tue–Sun',value['opening']['summary_en'])

    def test_known_weekly_closure_is_flagged_for_selected_day(self):
        record=dict(as_of_date='2026-11-07',**row(O='查到公开开放时段',P='周二至周日09:00–16:00',Q='周一闭馆'))
        with patch.object(ops,'record_for',return_value=record):
            note=ops.public_information('V','zh','2026-11-09')['schedule_note']
        self.assertIn('2026-11-09',note);self.assertIn('闭馆',note);self.assertIn(ops.CONTACT,note)

    def test_old_service_clauses_cannot_override_table_unknowns(self):
        with patch.object(ops,'record_for',return_value={'activities':{'status':'unknown'}}):
            text=ops.cultural_context_text('V','介绍制笔技艺，记载可观摩制作，并有墨锭制作体验。')
        self.assertIn('制笔技艺',text);self.assertNotIn('体验',text);self.assertNotIn('观摩',text)

    def test_english_passive_service_and_list_do_not_leak(self):
        raw="The official introduction lists brush-making and ink-making techniques, records that production can be observed, and includes rubbing, gold-tracing and ink-cake-making experiences. Specific bookable content to be verified separately."
        with patch.object(ops,'record_for',return_value={'activities':{'status':'unknown'}}):text=ops.cultural_context_text('V',raw)
        self.assertIn('brush-making',text)
        for word in ['observed','rubbing','gold-tracing','experiences','bookable']:self.assertNotIn(word,text)

    def test_exact_id_read_and_private_provenance(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'outputs') as folder:
            path=Path(folder)/'facts.json'
            record=dict(name='测试馆',as_of_date='2026-11-07',imported_at='2026-11-07T00:00:00Z',
                        workbook_sha256='abc',sheet='Sheet1',row=3,**row())
            path.write_text(json.dumps({'schema_version':1,'records':{'V':record}}),encoding='utf-8')
            with patch.object(ops,'PATH',path):
                self.assertIsNone(ops.record_for('other'))
                public=ops.public_information('V')
                self.assertNotIn('workbook',json.dumps(public))
                self.assertNotIn('source',json.dumps(public))
                self.assertIn(ops.CONTACT,public['opening']['summary'])
                evidence=ops.operations_evidence('V')
                self.assertTrue(ops.is_operations_evidence(evidence))
                self.assertTrue(ops.is_private_evidence(evidence))

    def test_guide_supplies_local_row_and_hides_internal_citation(self):
        evidence=dict(id='VENUE-OPS-TEST-V',venue_id='TEST-V',title='到访信息',url='local://venue-operations/TEST-V',
                      text='参观免费；活动及开放需要用户亲自联系场馆核查。',kind='venue_operations',scope='venue_operations',
                      source_type='local',visibility='internal')
        venue=SimpleNamespace(id='TEST-V',name='测试馆',address='地址')
        with patch.object(guide,'_guide_local',return_value=[]),patch.object(guide,'_web_retrieve',return_value={'status':'empty','evidence':[]}),patch.object(guide,'operations_evidence',return_value=evidence):
            found,status=guide.guide_retrieval(venue,'费用')
        self.assertEqual(found[0]['id'],evidence['id']);self.assertEqual(status['local'],'ok')
        calls=[]
        def fake(prompt):
            calls.append(prompt.to_string())
            return '参观免费。[VENUE-OPS-TEST-V]\n\n活动和开放需要用户亲自联系场馆核查。[VENUE-OPS-TEST-V]'
        with patch.object(guide,'guide_retrieval',return_value=(found,status)),patch.object(guide,'guide_model',RunnableLambda(fake)):
            answer=guide.guide(venue,'费用和开放')
        self.assertEqual(answer['status'],'answered');self.assertEqual(answer['citations'],[])
        self.assertNotIn('VENUE-OPS-',answer['answer']);self.assertNotIn('local://',answer['answer'])
        self.assertIn(ops.CONTACT,calls[0]);self.assertIn('参观免费',calls[0])

    def test_natural_contact_wording_is_not_repeated(self):
        evidence=dict(id='VENUE-OPS-TEST-V',venue_id='TEST-V',title='到访信息',url='local://venue-operations/TEST-V',
                      text='体验需要联系核查',kind='venue_operations',source_type='local',visibility='internal')
        answer='该馆的到访安排尚未确认。[VENUE-OPS-TEST-V]\n\n体验需要您亲自联系场馆核查。[VENUE-OPS-TEST-V]'
        with patch.object(guide,'guide_retrieval',return_value=([evidence],{'local':'ok','web':'empty'})),patch.object(guide,'guide_model',RunnableLambda(lambda _:answer)):
            value=guide.guide(SimpleNamespace(id='TEST-V',name='测试馆',address='地址'),'现在有体验吗？')
        self.assertEqual(value['status'],'answered')
        self.assertNotIn('需要用户',value['answer'])
        self.assertEqual(value['answer'].count('亲自联系场馆核查'),1)

    def test_paid_admission_uses_table_once_and_unknown_activity_not_zero(self):
        from test_plan_a_contract import fixture
        args=fixture();venue=args[2][0];id=venue['id']
        facts={'as_of_date':'2026-11-07',**row(B='收费（公开参考价）',C='98',D='成人98元')}
        evidence=dict(id='VENUE-OPS-'+id,venue_id=id,project_id='',source_type='local',scope='venue_operations',
                      title='到访信息',url='local://venue-operations/'+id,text='成人98元',retrieved_at='2026-11-07',provenance={'visibility':'internal'})
        with patch.object(plan_a,'record_for',return_value=facts),patch.object(plan_a,'operations_evidence',return_value=evidence),patch.object(plan_a,'public_information',return_value={'admission':facts['admission']}),patch.object(plan_a,'visit_checks',return_value=[ops.CONTACT]):
            value=plan_a.build_plan_a(*args[:5],args[5],[],datetime.now(timezone.utc))
        fee=next(item for item in value['sections']['costs']['items'] if item['item_id']=='VENUE-'+id)
        self.assertTrue(fee['mandatory']);self.assertEqual(fee['amount'],98);self.assertEqual(fee['subtotal_cny'],196)
        activity=next(item for item in value['sections']['costs']['items'] if item['item_id']=='ACTIVITY-'+id)
        self.assertIsNone(activity['amount']);self.assertIsNone(activity['subtotal_cny'])
        self.assertIsNone(value['sections']['costs']['total_cny'])
        self.assertIn('visitor_information',value['sections']['stop_cards'][0])

if __name__=='__main__':unittest.main()
