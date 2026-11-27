"""Offline SOP A contracts and workflow regression. Synthetic data only."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from datetime import datetime,timezone,timedelta
from unittest.mock import patch,AsyncMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from types import SimpleNamespace
from app.database import Base
from app.models import Hotel
from app.ai.plan_a import build_plan_a,PlanEnvelopeV1,calculate_time
from app.ai.planner import PlanningSession,Plan,validate_requirements,shanghai_today
from app.ai.router import run,confirm,MessageInput,Confirmation

def fixture(version=1):
    day=shanghai_today()+timedelta(days=2)
    r=dict(hotel_id='SIM-H',check_in=str(day),check_out=str(day+timedelta(days=1)),adults=2,interests=['传统技艺'],duration_minutes=120,radius_km=5)
    hotel=dict(id='SIM-H',name='模拟酒店',address='模拟地址')
    doc=dict(id='SIM-D',venue_id='SIM-V',title='模拟公开资料',url='https://example.org/simulation',text='此模拟资料介绍传统技艺。',scope='venue_direct')
    venues=[dict(id='SIM-V',name='模拟文化馆',address='模拟场馆地址',knowledge=[doc])]
    copy=dict(theme='传统技艺阅读',fit_reason='围绕传统技艺兴趣阅读资料并记录问题。',stop_cards=[dict(venue_id='SIM-V',cultural_intro='模拟资料介绍传统技艺。',recommendation_reason='回应传统技艺兴趣。',learning_takeaway='记录文化理解。',source_ids=['SIM-D'])])
    price=dict(status='available',rooms=[dict(name='模拟房型',price=200,currency='CNY',source_url='https://example.org/quote')])
    return r,hotel,venues,price,[doc],copy

def sample(version=1):
    return build_plan_a(*fixture()[:5],fixture()[5],[],datetime(2026,10,26,tzinfo=timezone.utc),version=version)

class PlanAContractTests(unittest.TestCase):
    def test_hotel_combination_contract_rejects_tampered_allocations_and_totals(self):
        from app.room_combinations import attach_combinations
        args=list(fixture());r=args[0];price=args[3]
        price.update({key:r[key] for key in ('hotel_id','adults','check_in','check_out')})
        price['rooms'][0].update(price_scope='每间一晚参考价；税费与结算价以官网为准',conditions={'room_type_code':'SIM-DOUBLE','rate_code':'R','maximum_guests':2})
        attach_combinations(price)
        p=build_plan_a(*args[:5],args[5],[],datetime(2026,10,26,tzinfo=timezone.utc))
        self.assertTrue(p['hotel_price']['combinations'])
        changes=[lambda x:x['hotel_price'].update(adults=3),lambda x:x['hotel_price']['combinations'][0].update(display_price_sum=1),lambda x:x['hotel_price']['combinations'][0]['allocations'][0].update(adults=3),lambda x:x['hotel_price']['combinations'][0]['allocations'][0].update(quote_id='FAKE'),lambda x:x['hotel_price']['combinations'][0].update(stay_total=999)]
        for change in changes:
            bad=deepcopy(p);change(bad)
            with self.assertRaises(ValueError):PlanEnvelopeV1.model_validate(bad)
    def test_mandatory_cost_is_explicit_optional_metadata_not_inferred(self):
        from app.ai.plan_a import CostItem
        p=sample();items=p['sections']['costs']['items']
        self.assertTrue(all(item['mandatory'] is None for item in items))
        self.assertEqual([item for item in items if item['mandatory'] is True],[])
        optional=deepcopy(items[0]);optional['mandatory']=False
        self.assertFalse(CostItem.model_validate(optional).mandatory)
        old=deepcopy(optional);old.pop('mandatory')
        self.assertIsNone(CostItem.model_validate(old).mandatory)
        other=deepcopy(old);other['item_type']='other'
        parsed=CostItem.model_validate(other)
        self.assertEqual(parsed.item_type,'other');self.assertIsNone(parsed.mandatory)
        self.assertIsNone(parsed.subtotal_cny)
        bad=deepcopy(optional);bad['mandatory']='true'
        with self.assertRaises(ValueError):CostItem.model_validate(bad)
    def test_rich_activities_survive_assembly_and_budget_validation(self):
        args=list(fixture());card=args[5]['stop_cards'][0]
        card.update(cultural_intro='文化背景。'*100,recommendation_reason='回应兴趣。',learning_takeaway='理解技艺与生活的关联。',activities=[dict(description='了解该馆文化主题，到馆后根据实际开放内容安排参观。',kind='planning_suggestion',required_service=None,evidence_ids=['SIM-D'])])
        plan=build_plan_a(*args[:5],args[5],[],datetime(2026,10,26,tzinfo=timezone.utc))
        final=plan['sections']['stop_cards'][0]
        self.assertEqual(final['activities'],card['activities'])
        self.assertNotIn('阅读资料',plan['sections']['timeline'][1]['label'])
        self.assertGreater(len(final['cultural_intro']),180)
        final['cultural_intro']='文'*2601
        with self.assertRaises(ValueError):PlanEnvelopeV1.model_validate(plan)
    def test_unknown_transport_and_quantity_never_become_zero(self):
        p=sample();s=p['sections']
        self.assertEqual(len(s),7);self.assertIsNone(s['costs']['known_subtotal_cny']);self.assertIsNone(s['costs']['total_cny'])
        self.assertIsNone(s['costs']['items'][0]['quantity']);self.assertIsNone(s['costs']['items'][0]['subtotal_cny'])
        self.assertEqual(s['timeline'][0]['start_offset_minutes'],0)
        self.assertTrue(all(row['start_offset_minutes'] is None for row in s['timeline'][1:]))
        self.assertIsNone(s['time_check']['fits_time_budget']);self.assertEqual(p['validation']['semantic'],'pending')
        self.assertLessEqual(s['time_check']['known_minutes'],120)
    def test_forged_identity_offsets_claims_or_totals_fail(self):
        cases=[lambda p:p['sections']['timeline'][1].update(start_offset_minutes=5),lambda p:p['sections']['trip_conditions'].update(participants=8),lambda p:p['claims'][0].update(evidence_ids=['FAKE']),lambda p:p['sections']['costs'].update(known_subtotal_cny=0),lambda p:p['validation'].update(semantic='passed')]
        for change in cases:
            p=sample();change(p)
            with self.assertRaises(ValueError):PlanEnvelopeV1.model_validate(p)
    def test_optional_request_validation(self):
        r=fixture()[0];r.update(activity_date=r['check_in'],start_time='09:30',travel_mode='taxi',end_anchor='hotel',budget_cny=300)
        self.assertEqual(validate_requirements(r),([],[]))
        for key,value in [('activity_date','2000-01-01'),('start_time','25:00'),('budget_cny',float('nan')),('travel_mode','rocket')]:
            bad=deepcopy(r);bad[key]=value;self.assertTrue(validate_requirements(bad)[1])
    def test_generate_revise_confirm_keeps_draft_version_and_timestamp(self):
        engine=create_engine('sqlite://');Base.metadata.create_all(engine)
        r,h,v,price,citations,copy=fixture()
        with Session(engine) as db:
            db.add(Hotel(id=h['id'],name=h['name'],address=h['address'],latitude=31,longitude=121,status=1));db.commit()
            row=PlanningSession(id='SIM-S',user_id=1,state={},version=0);db.add(row)
            with patch('app.ai.planner.generate_plan_guides',side_effect=lambda venues,language:{v['id']:{'result':{'status':'unavailable','answer':'Guide unavailable in offline test.'},'evidence':[]} for v in venues}),patch('app.ai.planner.extract_message',return_value={}),patch('app.ai.planner.get_weather',return_value=None),patch('app.ai.planner.get_selected_routes',return_value=None),patch('app.ai.planner.retrieve_planner_venues',return_value=dict(candidates=v,citations=citations,venue_retrieval=[])),patch('app.prices.query_prices',new=AsyncMock(return_value=price)),patch('app.ai.planner.generate_plan_a_copy',return_value=copy):
                first=run(row,MessageInput(requirements=r),db)['data'];self.assertEqual(first['proposal']['version'],1)
                second=run(row,MessageInput(requirements=dict(start_time='10:00')),db)['data'];self.assertEqual(second['proposal']['version'],2)
            stamp=second['proposal']['generated_at']
            result=confirm('SIM-S',Confirmation(confirm=True,version=2),db,SimpleNamespace(id=1))['data']
            plan=db.query(Plan).first();self.assertEqual(plan.version,2);self.assertEqual(plan.created_at,stamp)
            self.assertEqual(plan.content['user_confirmation'],dict(confirmed=True,version=2));self.assertEqual(plan.content['validation']['semantic'],'pending')
        engine.dispose()

if __name__=='__main__':unittest.main()
