import sys,json,time,unittest
from pathlib import Path
from threading import Event,BoundedSemaphore
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
from unittest.mock import patch,AsyncMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from app.database import Base
from app.models import Hotel,Venue
from app.ai import planner_retrieval as retrieval
from app.ai.planner import build_graph,PlanningSession,Plan

def venue(id,name=None,km=1,status=1):return {'id':id,'name':name or id,'address':'上海公开地址','district':'黄浦区','distance_km':km,'status':status}
def document(id='D1',vid='v1',**extra):return {'id':id,'venue_id':vid,'title':'真实资料标题','url':'https://culture.gov.cn/article','text':'本馆有来源的文化资料。','kind':'venue_culture',**extra}
def web_document(id='WEB-ONE',**extra):
    result=document(id=id,vid='',source_type='web',kind='web_page',retrieved_at='2026-10-26T01:02:03+00:00',discovery_method='public_search');result.pop('venue_id');result.update(extra);return result
class PlannerRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.patches=[patch.object(retrieval,'_metadata',return_value=({}, {}, [])),patch.object(retrieval,'retired_ids',return_value={'retired'}),patch.object(retrieval,'_guide_project_context',return_value=[]),patch.object(retrieval,'retrieve',return_value=[]),patch.object(retrieval,'retrieve_web',return_value={'status':'empty','evidence':[],'searched':True})]
        self.metadata,self.retired,self.context,self.local,self.web=[p.start() for p in self.patches]
    def tearDown(self):
        for p in reversed(self.patches):p.stop()
    def test_local_empty_web_success_includes_exact_provenance(self):
        self.web.return_value={'status':'ok','evidence':[web_document(text='本馆有来源的香艺文化资料。')],'searched':True}
        result=retrieval.retrieve_planner_venues([venue('v1')],['香艺'],5)
        self.assertEqual(len(result['candidates']),1)
        item=result['candidates'][0]['knowledge'][0]
        self.assertEqual((item['venue_id'],item['scope'],item['source_type']),('v1','venue_direct','web'))
        self.assertEqual(result['citations'][0]['retrieved_at'],'2026-10-26T01:02:03+00:00')
        self.assertTrue(result['venue_retrieval'][0]['searched'])
    def test_local_failure_web_works_and_web_failure_local_works(self):
        self.local.side_effect=RuntimeError('embedding unavailable');self.web.return_value={'status':'ok','evidence':[web_document()],'searched':True}
        result=retrieval.retrieve_planner_venues([venue('v1')],['文化'],5)
        self.assertEqual(len(result['candidates']),1);self.assertEqual(result['venue_retrieval'][0]['local'],'unavailable')
        self.local.side_effect=None;self.local.return_value=[document()];self.web.side_effect=RuntimeError('web down')
        result=retrieval.retrieve_planner_venues([venue('v1')],['文化'],5)
        self.assertEqual(len(result['candidates']),1);self.assertEqual(result['venue_retrieval'][0]['web'],'unavailable')
        self.local.side_effect=RuntimeError('local down')
        result=retrieval.retrieve_planner_venues([venue('v1')],['文化'],5)
        self.assertEqual(result['candidates'],[])
    def test_radius_retired_inactive_and_invented_ids_never_queried(self):
        self.local.return_value=[document(vid='invented'),document(vid='outside'),document(vid='retired')]
        result=retrieval.retrieve_planner_venues([venue('v1'),venue('outside',km=6),venue('retired'),venue('inactive',status=0)],['文化'],5)
        self.assertEqual([call.args[0]['id'] for call in self.web.call_args_list],['v1'])
        self.assertEqual(result['candidates'],[])
        self.assertTrue(all(isinstance(call.args[0],dict) for call in self.web.call_args_list))
    def test_shortlist_semantic_then_verified_metadata_distance_and_max_three(self):
        self.local.return_value=[document(vid='v3')]
        records={'v1':{'status':'verified','category_ids':['crafts'],'project_codes':[],'evidence':[]}}
        self.metadata.return_value=(records,{'crafts':'香艺'},[])
        result=retrieval.retrieve_planner_venues([venue('v1','公开工坊',2),venue('v2',km=.2),venue('v3',km=3),venue('v4',km=4)],['香艺'],5)
        ids=[call.args[0]['id'] for call in self.web.call_args_list]
        self.assertEqual(ids,['v1','v2','v3']);self.assertEqual(len(result['venue_retrieval']),3)
        self.assertEqual(result['venue_retrieval'][0]['selection'],'verified_metadata_and_distance')
    def test_project_background_alone_never_makes_a_venue_recommendable(self):
        background=document(id='PROJECT',vid='',kind='project_culture',project_id='CODE')
        self.metadata.return_value=({'v1':{'status':'verified','project_codes':['CODE']}},{},[background])
        self.context.return_value=[{**background,'scope':'general_project_background','related_venue_id':'v1','association_basis':'verified_classification_project_code'}]
        result=retrieval.retrieve_planner_venues([venue('v1')],['文化'],5)
        self.assertEqual(result['candidates'],[]);self.context.assert_not_called()
        self.web.return_value={'status':'ok','evidence':[web_document()],'searched':True}
        result=retrieval.retrieve_planner_venues([venue('v1')],['文化'],5)
        self.assertEqual([d['scope'] for d in result['candidates'][0]['knowledge']],['venue_direct','general_project_background'])
    def test_exact_json_document_survives_chroma_failure(self):
        self.local.side_effect=RuntimeError('Chroma down');self.metadata.return_value=({}, {}, [document()])
        result=retrieval.retrieve_planner_venues([venue('v1')],['文化'],5)
        self.assertEqual(len(result['candidates']),1);self.assertEqual(result['venue_retrieval'][0]['local'],'ok')
    def test_all_radius_json_sources_precede_undocumented_nearest_three(self):
        self.local.side_effect=RuntimeError('Chroma unavailable')
        self.metadata.return_value=({}, {}, [document(id='D4',vid='v4'),document(id='D9',vid='v9'),document(id='D11',vid='v11')])
        result=retrieval.retrieve_planner_venues([venue('v'+str(i),km=i/3) for i in range(1,13)],['文化'],5)
        self.assertEqual([v['id'] for v in result['candidates']],['v4','v9','v11'])
        self.assertEqual([c.args[0]['id'] for c in self.web.call_args_list],['v4','v9','v11'])
        self.assertTrue(all(row['selection']=='exact_json_evidence' for row in result['venue_retrieval']))
        d=result['retrieval_diagnostics']
        self.assertEqual((d['nearby_count'],d['json_checked_count'],d['json_direct_venue_count'],d['web_selected_count'],d['web_unqueried_count']),(12,12,3,3,9))
    def test_json_documented_shortlist_retains_interest_priority(self):
        self.metadata.return_value=({'v5':{'status':'verified','category_ids':['craft']}},{'craft':'绒绣'},[document(id='D'+str(i),vid='v'+str(i)) for i in range(1,6)])
        result=retrieval.retrieve_planner_venues([venue('v'+str(i),km=i/2) for i in range(1,6)],['绒绣'],5)
        self.assertEqual([v['id'] for v in result['candidates']],['v5'])
    def test_web_only_interest_matches_keep_priority_without_unrelated_fallback(self):
        records={id:{'status':'verified','category_ids':['craft']} for id in ('v1','v2','v3')}
        self.metadata.return_value=(records,{'craft':'绒绣'},[document(id='D4',vid='v4'),document(id='D5',vid='v5'),document(id='D6',vid='v6')])
        self.web.side_effect=lambda v,q:{'status':'ok','searched':True,'evidence':[web_document(id='WEB-'+v['id'])]}
        result=retrieval.retrieve_planner_venues([venue('v'+str(i),km=i/2) for i in range(1,7)],['绒绣'],5)
        self.assertEqual([call.args[0]['id'] for call in self.web.call_args_list],['v1','v2','v3'])
        self.assertEqual([v['id'] for v in result['candidates']],['v1','v2','v3'])
        self.assertEqual(result['venue_retrieval'][0]['matched_interests'],['绒绣'])
    def test_diagnostics_distinguish_empty_radius_failures_and_partial_search(self):
        empty=retrieval.retrieve_planner_venues([],['文化'],5)
        self.assertEqual(empty['retrieval_diagnostics']['reason'],'no_venues_in_radius');self.local.assert_not_called();self.web.assert_not_called()
        partial=retrieval.retrieve_planner_venues([venue('v'+str(i),km=i/2) for i in range(1,6)],['文化'],5)
        self.assertEqual(partial['retrieval_diagnostics']['reason'],'evidence_not_obtained')
        self.assertEqual(partial['retrieval_diagnostics']['web_unqueried_count'],2)
        self.assertIn('尚未联网核查',partial['retrieval_diagnostics']['message'])
        self.local.side_effect=RuntimeError('down');self.web.side_effect=RuntimeError('down')
        failed=retrieval.retrieve_planner_venues([venue('v1')],['文化'],5)
        self.assertEqual(failed['retrieval_diagnostics']['reason'],'retrieval_failed')
    def test_sources_cannot_cross_venue_and_colliding_ids_are_explicit(self):
        self.local.return_value=[document(id='SHARED',vid='v1'),document(id='SHARED',vid='v2')]
        self.web.return_value={'status':'ok','evidence':[web_document(venue_id='other-venue')],'searched':True}
        result=retrieval.retrieve_planner_venues([venue('v1'),venue('v2')],['文化'],5)
        ids=[d['id'] for d in result['citations']]
        self.assertEqual(len(ids),len(set(ids)))
        for candidate in result['candidates']:
            self.assertTrue(all(d['venue_id']==candidate['id'] for d in candidate['knowledge']))
            self.assertTrue(all(d['source_type']=='local' for d in candidate['knowledge']))
    def test_local_timeout_does_not_starve_web_and_total_wait_is_bounded(self):
        release=Event();self.local.side_effect=lambda *args:release.wait(.5) or []
        self.web.return_value={'status':'ok','evidence':[web_document()],'searched':True}
        try:
            with patch.object(retrieval,'TOTAL_WAIT',.12),patch.object(retrieval,'LOCAL_HEAD_START',.02):
                start=time.monotonic();result=retrieval.retrieve_planner_venues([venue('v1')],['文化'],5);elapsed=time.monotonic()-start
            self.assertLess(elapsed,.3);self.assertEqual(len(result['candidates']),1);self.assertEqual(result['venue_retrieval'][0]['local'],'timeout')
        finally:release.set();time.sleep(.02)
    def test_global_slots_reject_queue_growth(self):
        release=Event();pool=ThreadPoolExecutor(max_workers=1);slots=BoundedSemaphore(1)
        try:
            first=retrieval._submit(pool,slots,release.wait,.3)
            self.assertIsNone(retrieval._submit(pool,slots,lambda:None))
            release.set();first.result(timeout=1)
            self.assertIsNotNone(retrieval._submit(pool,slots,lambda:True))
        finally:release.set();pool.shutdown()
    def test_web_evidence_enters_generation_and_confirmation_does_not_search_again(self):
        engine=create_engine('sqlite://');Base.metadata.create_all(engine)
        self.web.return_value={'status':'ok','evidence':[web_document()],'searched':True}
        captured={}
        def generate(context):
            captured.update(context)
            return {'theme':'文化阅读','fit_reason':'回应香艺兴趣','stop_cards':[{'venue_id':v['id'],'cultural_intro':'本馆有来源的文化资料。','recommendation_reason':'回应兴趣','learning_takeaway':'记录文化问题','source_ids':[d['id'] for d in v['knowledge']]} for v in context['candidates']]}
        tomorrow=date.today()+timedelta(days=1)
        requirements={'hotel_id':'hotel','check_in':str(tomorrow),'check_out':str(tomorrow+timedelta(days=1)),'adults':2,'interests':['香艺'],'duration_minutes':60,'radius_km':5}
        with Session(engine) as db:
            db.add(Hotel(id='hotel',name='Hotel',address='上海',longitude=121,latitude=31,status=1))
            db.add(Venue(id='v1',name='公开香艺工坊',address='上海',longitude=121,latitude=31,status=1));db.commit()
            with patch('app.ai.planner.generate_plan_guides',side_effect=lambda venues,language:{v['id']:{'result':{'status':'unavailable','answer':'Guide unavailable in offline test.'},'evidence':[]} for v in venues}),patch('app.ai.planner.extract_message',return_value={}),patch('app.ai.planner.get_weather',return_value=None),patch('app.ai.planner.get_selected_routes',return_value=None),patch('app.prices.query_prices',new=AsyncMock(return_value={'status':'unavailable','rooms':[]})),patch('app.ai.planner.generate_plan_a_copy',side_effect=generate):
                state=build_graph(db).invoke({'message':'','requirements':requirements})
            self.assertEqual(state['status'],'awaiting_confirmation');self.assertIn('venue_web_retrieval',state['trace'])
            item=captured['candidates'][0]['knowledge'][0]
            self.assertEqual((item['id'],item['source_type'],item['scope']),('WEB-ONE','web','venue_direct'))
            self.assertEqual(item['discovery_method'],'public_search')
            self.assertEqual(captured['hotel']['id'],'hotel')
            self.assertEqual(captured['candidates'][0]['distance_km'],0.0)
            self.assertEqual(captured['hotel_price'],{'status':'unavailable','rooms':[]})
            self.assertEqual(state['proposal']['citations'][0]['venue_id'],'v1')
            calls=self.web.call_count
            row=PlanningSession(id='session',user_id=1,state=state,version=1);db.add(row);db.commit()
            done=build_graph(db,row).invoke({**state,'action':'confirm','confirmed':True});db.commit()
            self.assertEqual(done['status'],'submitted');self.assertEqual(self.web.call_count,calls)
            self.assertEqual(db.scalar(select(Plan)).created_at,state['created_at'])
        engine.dispose()
if __name__=='__main__':unittest.main()
