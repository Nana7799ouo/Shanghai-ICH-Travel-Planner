"""Critical boundaries independent of external model/network availability."""
import sys
from pathlib import Path
from types import SimpleNamespace
from datetime import date,timedelta
import unittest
from contextlib import contextmanager
@contextmanager
def raises(kind):
    holder=SimpleNamespace(value=None)
    try:yield holder
    except kind as error:holder.value=error
    else:raise AssertionError('Expected exception was not raised')
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from fastapi import HTTPException
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.database import Base
from app.ai.providers import DEMO
from app.ai.knowledge import validate_citations
from app.ai.planner import validate_requirements,build_graph,PlanningSession
from app.ai.router import owned,confirm,Confirmation

def test_demo_paths():
    assert DEMO==Path(__file__).resolve().parents[1]
    assert (DEMO/'data/chroma').is_relative_to(DEMO)

def test_validation_does_not_fabricate():
    r={};missing,errors=validate_requirements(r)
    assert 'hotel_id' in missing and 'check_in' in missing and r=={}
    r=dict(hotel_id='H',check_in='2000-01-01',check_out='2000-01-02',adults=9,interests=['木工'],duration_minutes=60,radius_km=5)
    _,errors=validate_requirements(r)
    assert len(errors)>=2

def test_graph_actually_routes_missing_fields():
    class DB:
        def query(self,*a):return self
        def filter(self,*a):return self
        def all(self):return []
    state=build_graph(DB()).invoke(dict(message='',requirements={}))
    assert state['status']=='needs_information'
    assert state['trace']==['user_request','extract','missing_followup']
    assert not state['proposal']

def test_explicit_form_overrides_language_and_nested_input_rejected():
    from unittest.mock import patch
    class DB:
        def query(self,*a):return self
        def filter(self,*a):return self
        def all(self):return []
    with patch('app.ai.planner.extract_message',return_value={'adults':4}):
        state=build_graph(DB()).invoke(dict(message='4人',requirements={},explicit_requirements={'adults':2}))
    assert state['requirements']['adults']==2
    _,errors=validate_requirements(dict(interests=[{'phone':'hidden'}],hotel_id=['bad']))
    assert len(errors)==2

def test_unregistered_or_missing_citation_rejected():
    e=[dict(id='D1',title='来源',url='https://example.org',text='有据事实')]
    with raises(ValueError):validate_citations('无引用事实',e)
    with raises(ValueError):validate_citations('事实[FAKE]',e)
    assert validate_citations('事实[D1]',e)[0]['url']=='https://example.org'

def test_grouped_numeric_and_markdown_citations():
    from app.ai.knowledge import normalize_citations,CitationError
    evidence=[dict(id='DOC-ONE',title='甲',url='https://example.org/one',text='木艺'),dict(id='DOC-TWO',title='乙',url='https://example.org/two',text='刺绣')]
    answer,refs=normalize_citations('两种技艺[1，2]；木艺[DOC-ONE](https://example.org/one)。[官网](https://example.org) [策划建议]',evidence)
    assert '[DOC-ONE][DOC-TWO]' in answer
    assert len(refs)==2
    with raises(CitationError):normalize_citations('事实[DOC-ONE,MADE-UP]',evidence)
    with raises(CitationError):normalize_citations('事实[DOC-ONE](https://malicious.example)',evidence)
    with raises(CitationError):normalize_citations('[99](https://example.org) 有据[DOC-ONE]',evidence)
    with raises(CitationError):normalize_citations('[官网](https://example.org)',evidence)
    with raises(CitationError):normalize_citations('',evidence)
    with raises(CitationError):normalize_citations('[1]',[])

def test_citation_repair_is_bounded_and_cannot_accept_unknown_source():
    from unittest.mock import patch
    from langchain_core.runnables import RunnableLambda
    from langchain_core.prompts import ChatPromptTemplate
    from app.ai.knowledge import grounded_generation,CitationError
    evidence=[dict(id='DOC-ONE',title='甲',url='https://example.org/one',text='木艺')]
    calls=[]
    def invalid_model(prompt):
        calls.append(prompt)
        return '捏造引用[NONEXISTENT]'
    with patch('app.ai.knowledge.model',RunnableLambda(invalid_model)):
        with raises(CitationError):grounded_generation(ChatPromptTemplate.from_template('{question} {citation_rules}'),{'question':'介绍木艺'},evidence)
    assert len(calls)==2

def test_session_ownership_and_confirmation():
    engine=create_engine('sqlite:///:memory:');Base.metadata.create_all(engine)
    with Session(engine) as db:
        row=PlanningSession(id='s',user_id=1,state=dict(status='needs_information',requirements={}),version=1);db.add(row);db.commit()
        with raises(HTTPException) as exc:owned(db,'s',SimpleNamespace(id=2))
        assert exc.value.status_code==404
        with raises(HTTPException) as exc:confirm('s',Confirmation(confirm=True,version=1),db,SimpleNamespace(id=1))
        assert exc.value.status_code==409
        row.state=dict(status='awaiting_confirmation',proposal=dict(title='草案'));db.commit()
        with raises(HTTPException) as exc:confirm('s',Confirmation(confirm=True,version=0),db,SimpleNamespace(id=1))
        assert exc.value.status_code==409
        result=confirm('s',Confirmation(confirm=True,version=1),db,SimpleNamespace(id=1))
        assert result['data']['status']=='submitted'

if __name__=='__main__':
    suite=unittest.TestSuite(unittest.FunctionTestCase(v) for k,v in list(globals().items()) if k.startswith('test_') and callable(v))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(not result.wasSuccessful())
