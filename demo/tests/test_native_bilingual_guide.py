"""Native bilingual contracts, entirely offline."""
import sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.ai import knowledge as k,bilingual as b
from app.ai.router import GuideInput,MessageInput
V=SimpleNamespace(id='V',name='原名',address='地址')
E=dict(id='D',title='中文',text='中文',url='https://example.org',venue_id='V',kind='venue_culture',source_type='local')
A='The craft uses coloured threads.[D]\n\nThe evidence does not establish current lessons.'
class NativeGuide(unittest.TestCase):
    def test_validation_and_defaults(self):
        self.assertEqual(GuideInput().language,'zh')
        self.assertIsNone(MessageInput().language)
        for cls in (GuideInput,MessageInput):
            with self.assertRaises(ValidationError):cls(language='fr')
    def test_same_id_translation_preserves_ownership(self):
        with patch.object(b,'original_documents',return_value={'D':E}),patch.object(b,'english_documents',return_value={'D':dict(title='English',text='Threads',url='https://evil',venue_id='WRONG')}):
            out=b.localize_evidence([E],'en')[0]
        self.assertEqual((out['id'],out['venue_id'],out['url']),('D','V',E['url']))
        self.assertEqual(out['title'],'English')
        self.assertEqual(b.localize_evidence([E],'zh'),[E])
    def test_changed_resource_fields_and_web_evidence(self):
        row=dict(name='Old',address='Old street',name_en='Translated',address_en='Translated street')
        with patch.object(b,'resources',return_value={'V':row}):
            self.assertEqual(b.resource_display('venue','V','New','Old street','en')['name'],'New')
            self.assertEqual(b.resource_display('venue','V','Old','New street','en')['address'],'New street')
        with patch.object(b,'original_documents',return_value={'D':E}),patch.object(b,'english_documents',return_value={'D':dict(title='English',text='Translated')}):
            changed={**E,'text':'New evidence'}
            web={**E,'source_type':'web'}
            self.assertEqual(b.localize_evidence([changed,web],'en'),[changed,web])
    def test_native_prompt_and_repair(self):
        calls=[];answers=iter(['Invalid uncited answer',A])
        def model(prompt):calls.append(prompt.to_messages());return next(answers)
        with patch.object(k,'guide_model',RunnableLambda(model)):
            answer,citations,length=k.guide_generation(V,'Explain the craft',[E],{},'en')
        self.assertTrue(answer.startswith(A));self.assertEqual(citations[0]['id'],'D')
        self.assertIn('native English',calls[0][0].content)
        self.assertIn('English only',calls[1][0].content)
        self.assertIn('原名',calls[0][1].content)
    def test_no_evidence_controlled_english(self):
        with patch.object(k,'guide_retrieval',return_value=([],dict(local='empty',web='empty'))):out=k.guide(V,'What craft?','en')
        self.assertEqual(out['language'],'en');self.assertEqual(out['status'],'insufficient_local_evidence')
        import re
        self.assertFalse(re.search(r'[\u4e00-\u9fff]',out['answer']))
    def test_incomplete_citation_rejected(self):
        with self.assertRaises(k.CitationError) as error:k._check_guide_answer(A+' [VENUE', [E], 'en')
        self.assertEqual(error.exception.category,'incomplete_citation')
    def test_archived_activity_metadata_is_not_model_evidence(self):
        prompts=[]
        def generate(prompt):prompts.append(prompt.to_messages()[1].content);return A
        with patch.object(k,'guide_model',RunnableLambda(generate)):
            k.guide_generation(V,'Explain',[{**E,'card':{'content_summary':'LEGACY_ACTIVITY_MUST_NOT_LEAK'}}],{},'en')
        self.assertNotIn('LEGACY_ACTIVITY_MUST_NOT_LEAK',prompts[0])
    def test_english_name_omits_canonical_parenthetical(self):
        with patch.object(k,'resource_display',return_value=dict(name='Thread Museum',address='River Road')),patch.object(k,'guide_model',RunnableLambda(lambda _: 'Thread Museum (原名) uses coloured threads.[D]\n\nCurrent lessons are not established.')):
            answer,_,_=k.guide_generation(V,'Explain',[E],{},'en')
        self.assertNotIn('原名',answer)
        self.assertIn('Thread Museum',answer)
    def test_alias_names_and_addresses(self):
        with patch.object(b,'resources',return_value={'V':dict(name_en='Thread Museum',address_en='No. 9 River Road'),'W':dict(name_en='Other',address_en='Elsewhere')}):
            self.assertEqual(b.alias_ids('venue','thread'),['V'])
            self.assertEqual(b.alias_ids('venue','river road'),['V'])
            self.assertEqual(b.alias_ids('venue','%'),[])
if __name__=='__main__':unittest.main()
