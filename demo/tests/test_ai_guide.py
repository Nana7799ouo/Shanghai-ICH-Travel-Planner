import sys,unittest,time,threading,tempfile,json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from langchain_core.runnables import RunnableLambda
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.ai import knowledge as k
VENUE=SimpleNamespace(id='TEST-GUIDE',name='测试场馆',address='已确认地址',status=1)
LOCAL=dict(id='LOCAL-A',venue_id=VENUE.id,title='本地文化记录',url='https://example.org/local',text='该馆介绍绒绣纹样。',source_type='local',kind='venue_culture',scope='venue_direct')
WEB=dict(id='WEB-A',title='网页介绍',url='https://example.org/web',text='绒绣背景资料。',source_type='web',retrieved_at='2026-11-08T00:00:00Z')
ANSWER='### 文化背景\n绒绣以彩色绒线表现纹样。[LOCAL-A]\n### 活动与参观收获\n留意纹样。\n\n您还想了解什么？'
class GuideContracts(unittest.TestCase):
    def call(self,answers,local=None,web=None,question='介绍'):
        calls=[];outputs=iter(answers)
        def fake(prompt):calls.append(prompt);return next(outputs)
        with patch.object(k,'_guide_local',side_effect=local or (lambda *_:[LOCAL])),patch.object(k,'_web_retrieve',return_value=web or dict(status='ok',searched=True,evidence=[WEB])),patch.object(k,'guide_model',RunnableLambda(fake)):
            result=k.guide(VENUE,question)
        return result,calls
    def test_local_is_required_even_when_web_succeeds(self):
        result,calls=self.call([],local=lambda *_:[])
        self.assertEqual(result['status'],'insufficient_local_evidence');self.assertEqual(calls,[])
    def test_standard_prompt_and_program_owned_current_address(self):
        result,calls=self.call([ANSWER],question='');messages=calls[0].to_messages()
        self.assertEqual(result['status'],'answered');self.assertTrue(result['answer'].startswith('欢迎来到 **测试场馆**'))
        self.assertIn('已确认地址',result['answer'])
        self.assertIn('不设业务字数上限',messages[0].content)
        self.assertIn('场馆历史举办的活动',messages[0].content)
        self.assertIn('必须实际使用该场馆本地知识',messages[0].content)
        self.assertIn('无具体提问',messages[1].content)
        self.assertIn('本地文化记录',messages[1].content)
    def test_specific_question_first_has_no_prefixed_opening(self):
        result,_=self.call([ANSWER],question='有什么技艺特点？')
        self.assertTrue(result['answer'].startswith('### 文化背景'))
    def test_long_answer_is_not_shortened_or_repaired(self):
        long='文化细节。'*500+'[LOCAL-A]\n\n还想了解什么？'
        result,calls=self.call([long],question='详细讲解')
        self.assertEqual(result['status'],'answered');self.assertEqual(result['answer'],long);self.assertGreater(result['answer_length'],2000);self.assertEqual(len(calls),1)
    def test_citing_only_web_requires_one_local_source_repair(self):
        result,calls=self.call(['文化[WEB-A]。',ANSWER]);self.assertEqual(result['status'],'answered');self.assertEqual(len(calls),2)
        self.assertIn('必须实际使用本地资料',calls[1].to_messages()[0].content)
        self.assertNotIn('目标≤260',calls[1].to_messages()[0].content)
    def test_bad_or_missing_citations_are_still_rejected(self):
        for draft in ['文化[INVENTED]。','没有引用','文化[LOCAL-A] [BROKEN']:
            result,calls=self.call([draft,draft]);self.assertEqual(result['status'],'unavailable');self.assertEqual(len(calls),2)
    def test_uncertainty_and_suggestions_do_not_need_spurious_citations(self):
        text='文化[LOCAL-A]。\n\n课程暂未确认。\n\n建议留意纹样。\n\n还想了解什么？'
        result,calls=self.call([text],question='介绍')
        self.assertEqual(result['answer'],text);self.assertEqual(len(result['citations']),1)
    def test_local_timeout_is_bounded_and_not_silently_replaced_by_web(self):
        release=threading.Event()
        def slow(*_):release.wait(.5);return []
        started=time.monotonic()
        try:
            with patch.object(k,'GUIDE_LOCAL_WAIT',.02),patch.object(k,'GUIDE_RETRIEVAL_WAIT',.04):result,calls=self.call([],local=slow)
            self.assertLess(time.monotonic()-started,.3);self.assertEqual(result['status'],'insufficient_local_evidence');self.assertFalse(calls)
        finally:release.set()
    def test_exact_verified_active_classification_adds_project_context_only(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'outputs/verification') as directory:
            root=Path(directory);(root/'data/knowledge_processed').mkdir(parents=True)
            doc=dict(id='PROJECT-149',project_id='Ⅶ-18',kind='project_culture',title='绒绣',url='https://example.org/project',text='1840年传入上海的已登记背景。')
            others=[{**doc,'id':'OTHER-'+str(i),'project_id':str(i)} for i in range(3)]
            (root/'data/knowledge_processed/documents.json').write_text(json.dumps([doc,*others]),encoding='utf-8')
            row=dict(venue_id='CONFIRMED',status='verified',project_codes=['Ⅶ-18','0','1'])
            path=root/'data/venue_classification.json'
            path.write_text(json.dumps(dict(venues=[row])),encoding='utf-8')
            venue=dict(id='CONFIRMED',name='名称不参与匹配',status=1)
            with patch.object(k,'DEMO',root),patch.object(k,'retired_ids',return_value=set()):
                result=k._guide_project_context(venue)
                self.assertEqual(len(result),2)
                self.assertEqual(result[0]['id'],doc['id']);self.assertEqual(result[0]['text'],doc['text'])
                self.assertEqual(result[0]['url'],doc['url']);self.assertEqual(result[0]['scope'],'general_project_background')
                self.assertEqual(result[0]['source_type'],'local')
                self.assertEqual(k._guide_project_context({**venue,'id':'SAME-NAME'}),[])
                self.assertEqual(k._guide_project_context({**venue,'status':0}),[])
                with patch.object(k,'retrieve',side_effect=RuntimeError('offline')):
                    self.assertEqual(k._guide_local(venue,'问题')[0]['id'],doc['id'])
                row['status']='provisional';path.write_text(json.dumps(dict(venues=[row])),encoding='utf-8')
                self.assertEqual(k._guide_project_context(venue),[])
                row['status']='verified';path.write_text(json.dumps(dict(venues=[row])),encoding='utf-8')
                with patch.object(k,'retired_ids',return_value={'CONFIRMED'}):self.assertEqual(k._guide_project_context(venue),[])

    def test_retired_venue_rejected_before_retrieval(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session
        from fastapi import HTTPException
        from app.database import Base
        from app.models import Venue
        from app.ai.router import venue_guide,GuideInput
        engine=create_engine('sqlite:///:memory:');Base.metadata.create_all(engine)
        with Session(engine) as db:
            db.add(Venue(id='RETIRED',name='退役馆',address='地址',district='',longitude=121,latitude=31,status=1));db.commit()
            with patch('app.ai.router.retired_ids',return_value={'RETIRED'}),patch('app.ai.router.guide') as mock:
                with self.assertRaises(HTTPException) as error:venue_guide(GuideInput(venue_id='RETIRED'),db,SimpleNamespace(id=1))
                self.assertEqual(error.exception.status_code,404);mock.assert_not_called()


if __name__=='__main__':unittest.main()
