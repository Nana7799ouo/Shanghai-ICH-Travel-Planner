import sys,unittest,threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.ai import guide_stream as s,knowledge as k
V=SimpleNamespace(id='V',name='场馆',address='当前地址',status=1)
E=dict(id='L',title='本地',text='文化背景',url='https://example.org',kind='venue_culture',venue_id='V',source_type='local',scope='venue_direct')
PRIVATE=dict(id='VENUE-OPS-V',title='到访记录',text='未知费用',url='local://venue-operations/V',kind='venue_operations',venue_id='V',source_type='local',visibility='internal')

class StreamTests(unittest.TestCase):
    def test_numeric_citations_and_grounded_editor_replacement(self):
        filter=s.CitationFilter([PRIVATE['id']],{'1':PRIVATE['id'],'文档1':PRIVATE['id'],'2':'L'})
        self.assertEqual(filter.feed('事实[文档1, 2]'),'事实[L]')
        def model(*args,**kwargs):yield '待修正的描述[1]'
        with patch.object(k,'prepare_guide',return_value=([E],{})),patch.object(s,'mcp_stream',side_effect=model) as upstream,patch.object(s,'review_grounding',return_value={'ok':False,'issues':['Unsupported detail'],'corrected_answer':'来源记录的文化[1]。'}):
            events=list(s.guide_events(V,'介绍'))
        self.assertEqual(upstream.call_count,1);self.assertEqual(events[-1]['type'],'complete');self.assertIn('来源记录的文化[L]',events[-1]['result']['answer']);self.assertNotIn('待修正',events[-1]['result']['answer'])
    def test_default_order_checks_historical_event_before_visit(self):
        bad='### 文化背景\n文化[L]\n### 活动与参观收获\n参观\n### 往昔活动\n历史'
        with patch('app.venue_operations.record_for',return_value={'activities':{'status':'historical'}}):
            with self.assertRaises(k.CitationError):k.checked_guide_answer(V,'',bad,[E])
            good='### 文化背景\n文化[L]\n### 往昔活动\n历史\n### 活动与参观收获\n建议'
            self.assertIn('往昔活动',k.checked_guide_answer(V,'',good,[E])[0])
    def test_semantic_review_can_trigger_one_factual_repair(self):
        drafts=iter(['无据机理[L]','只讲来源中的文化[L]'])
        def model(*args,**kwargs):yield next(drafts)
        with patch.object(k,'prepare_guide',return_value=([E],{})),patch.object(s,'mcp_stream',side_effect=model),patch.object(s,'review_grounding',side_effect=[{'ok':False,'issues':['Unseen technical mechanism']},{'ok':True,'issues':[]}]):
            events=list(s.guide_events(V,'介绍'))
        self.assertEqual(sum(e['type']=='reset' for e in events),2);self.assertEqual(events[-1]['type'],'complete');self.assertNotIn('无据机理',events[-1]['result']['answer'])
    def events(self,parts,evidence=None,question='介绍'):
        def model(*args,**kwargs):yield from parts
        with patch.object(s,'review_grounding',return_value={'ok':True,'issues':[]}),patch.object(k,'prepare_guide',return_value=(evidence or [E],dict(local='ok',web='empty'))),patch.object(s,'mcp_stream',side_effect=model):return list(s.guide_events(V,question))
    def test_deltas_are_delivered_before_generation_finishes(self):
        release=threading.Event()
        def model(*args,**kwargs):
            yield '真实第一段[L]。';self.assertTrue(release.is_set());yield '继续讲解。'
        with patch.object(s,'review_grounding',return_value={'ok':True,'issues':[]}),patch.object(k,'prepare_guide',return_value=([E],{})),patch.object(s,'mcp_stream',side_effect=model):
            events=s.guide_events(V,'详细介绍');self.assertEqual(next(events)['type'],'status');next(events);next(events)
            first=next(events);self.assertEqual(first['type'],'delta');self.assertIn('真实第一段',first['text']);release.set();rest=list(events)
        self.assertEqual(rest[-1]['type'],'complete');self.assertEqual(rest[-1]['result']['status'],'answered')
    def test_long_body_no_word_or_paragraph_cap_and_followup(self):
        events=self.events(['### 文化背景\n'+'有依据的文化细节。'*400+'[L]\n### 活动与参观收获\n观察纹样。'],question='')
        result=events[-1]['result'];self.assertEqual(result['status'],'answered');self.assertGreater(result['answer_length'],3000);self.assertTrue(result['answer'].endswith('？'));self.assertTrue(result['answer'].startswith('欢迎来到'))
    def test_split_grouped_private_ids_never_reach_client(self):
        f=s.CitationFilter([PRIVATE['id']]);visible=''.join(f.feed(c) for c in '事实[VENUE-OPS-V, L]。')
        self.assertEqual(visible,'事实[L]。')
        events=self.events(['历史[L]，参观[VENUE-','OPS-V]。'],[E,PRIVATE])
        self.assertNotIn('VENUE-OPS', ''.join(e.get('text','') for e in events))
        self.assertNotIn('local://',str(next(e for e in events if e['type']=='context')))
        self.assertEqual(len(events[-1]['result']['citations']),1)
    def test_missing_local_never_calls_model(self):
        with patch.object(s,'review_grounding',return_value={'ok':True,'issues':[]}),patch.object(k,'prepare_guide',return_value=([],{})),patch.object(s,'mcp_stream') as model:
            result=list(s.guide_events(V));self.assertEqual(result[-1]['result']['status'],'insufficient_local_evidence');model.assert_not_called()
    def test_workshop_name_does_not_erase_reviewed_english_culture(self):
        curated={**E,'id':'VCORP-V','text':'The Xiangyi Workshop follows a named incense-blending tradition.','provenance':{'user_supplied_corpus':True}}
        self.assertEqual(k.guide_cultural_text('V',curated),curated['text'])
        with patch.object(k,'cultural_context_text',return_value=''):
            self.assertEqual(k.guide_cultural_text('V',{**curated,'source_type':'web'}),'')
    def test_busy_local_pool_does_not_drop_exact_id_corpus(self):
        from app import venue_corpus
        curated={**E,'id':'VCORP-V','provenance':{'user_supplied_corpus':True}}
        with patch.object(k,'_submit_bounded',return_value=None),patch.object(venue_corpus,'documents',return_value=[curated]),patch.object(k,'operations_evidence',return_value=PRIVATE):
            evidence,status=k.guide_retrieval(V,'')
        self.assertIn('VCORP-V',k.required_local_ids(evidence));self.assertEqual(status['local'],'ok')
    def test_partial_upstream_failure_is_not_a_success(self):
        def broken(*args,**kwargs):yield '未完成的段落';raise RuntimeError('network')
        with patch.object(s,'review_grounding',return_value={'ok':True,'issues':[]}),patch.object(k,'prepare_guide',return_value=([E],{})),patch.object(s,'mcp_stream',side_effect=broken):events=list(s.guide_events(V,'介绍'))
        self.assertTrue(any(e['type']=='delta' for e in events));self.assertEqual(events[-1]['type'],'error');self.assertFalse(any(e['type']=='complete' for e in events))
    def test_unused_local_source_gets_one_repair(self):
        web={**E,'id':'W','source_type':'web'};drafts=iter([['仅网页[W]'],['本地文化[L]']])
        def model(*args,**kwargs):yield from next(drafts)
        with patch.object(s,'review_grounding',return_value={'ok':True,'issues':[]}),patch.object(k,'prepare_guide',return_value=([E,web],{})),patch.object(s,'mcp_stream',side_effect=model):events=list(s.guide_events(V,'介绍'))
        self.assertEqual(sum(e['type']=='reset' for e in events),2);self.assertEqual(events[-1]['type'],'complete');self.assertIn('本地文化',events[-1]['result']['answer'])
    def test_cancellation_closes_upstream(self):
        stop=threading.Event();closed=[]
        def model(*args,**kwargs):
            try:yield '文化[L]';yield '不应展示'
            finally:closed.append(True)
        with patch.object(s,'review_grounding',return_value={'ok':True,'issues':[]}),patch.object(k,'prepare_guide',return_value=([E],{})),patch.object(s,'mcp_stream',side_effect=model):
            events=s.guide_events(V,'介绍',cancel_event=stop)
            for event in events:
                if event['type']=='delta':stop.set()
        self.assertTrue(closed)
    def test_stream_http_requires_auth_and_selection_skips_model(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.auth import get_current_user
        from app.ai.router import resolve_guide_venue
        client=TestClient(app)
        self.assertEqual(client.post('/api/ai/venue-guide/stream',json={'venue_name':'test'}).status_code,401)
        app.dependency_overrides[get_current_user]=lambda:SimpleNamespace(id=9000)
        try:
            with patch('app.ai.router.resolve_guide_venue',return_value=dict(status='needs_selection',venues=[])),patch.object(s,'mcp_stream') as model:
                response=client.post('/api/ai/venue-guide/stream',json={'venue_name':'馆'})
                self.assertIn('text/event-stream',response.headers['content-type']);self.assertIn('no-transform',response.headers['cache-control']);self.assertIn('needs_selection',response.text);model.assert_not_called()
        finally:app.dependency_overrides.pop(get_current_user,None)

if __name__=='__main__':unittest.main()
