import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from app import venue_identity,venue_corpus
from app.ai import knowledge
from summarize_venue_corpus import validate
from import_venue_corpus import select_context,aliases

class CorpusTests(unittest.TestCase):
    def test_exact_current_identity_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'data').mkdir();(root/'data/venue_identity_updates.json').write_text(json.dumps({'aliases':{'old':'new'},'overrides':{'new':{'address':'Verified address'}}}),encoding='utf-8')
            with patch.object(venue_identity,'DEMO_ROOT',root):
                self.assertEqual(venue_identity.canonical_id('old'),'new')
                self.assertEqual(venue_identity.current_fields(dict(id='new',latitude=31,address='Old')),dict(id='new',latitude=31,address='Verified address'))
                self.assertEqual(venue_identity.current_fields(dict(id='unrelated',address='Old'))['address'],'Old')
    def test_short_craft_alias_selects_relevant_text(self):
        self.assertIn('丁蹄',aliases('丁蹄非遗文化展示馆','https://example.org'))
        context=select_context('丁蹄非遗文化展示馆','https://example.org',['无关内容','丁蹄是枫泾传统美食，报道曾介绍其文化展陈。','版权声明：不可用于文化事实。'])
        self.assertIn('丁蹄',context);self.assertNotIn('版权声明',context)
    def test_summary_requires_literal_witness_and_supported_numbers(self):
        row={'context':'上海某馆展陈介绍榫卯结构与传统木作工具，记录了地方木作文化。'}
        result={'scope':'venue_direct','identity_evidence':'上海某馆展陈介绍榫卯结构与传统木作工具','facts':[{'zh':'页面介绍榫卯结构和木作工具。','en':'The page describes mortise-and-tenon joints and woodworking tools.','support':'上海某馆展陈介绍榫卯结构与传统木作工具'}]}
        self.assertEqual(validate(row,result),result)
        with self.assertRaisesRegex(ValueError,'fact_witness'):validate(row,{**result,'facts':[{**result['facts'][0],'support':'这是不在网页中的工艺历史说明。'}]})
        with self.assertRaisesRegex(ValueError,'unsupported_number'):validate(row,{**result,'facts':[{**result['facts'][0],'en':'Founded in 2020.'}]})
    def test_exact_corpus_fallback_survives_embedding_failure(self):
        doc=dict(id='VCORP-X',venue_id='V',title='Culture',url='https://example.org',text='Supported craft background.',kind='venue_culture')
        with patch.object(knowledge,'retrieve',side_effect=RuntimeError('cold')) as semantic,patch.object(venue_corpus,'documents',return_value=[doc]),patch.object(knowledge,'_guide_project_context',return_value=[]):
            result=knowledge._guide_local(dict(id='V',name='Venue',status=1),'craft')
        self.assertEqual(result[0]['id'],'VCORP-X')
        semantic.assert_not_called()
    def test_retired_identity_never_returns_corpus(self):
        with patch.object(venue_corpus,'retired_ids',return_value={'old'}):self.assertEqual(venue_corpus.documents('old'),[])

if __name__=='__main__':unittest.main()
