"""Structured business facts must survive the one bounded citation repair."""
import sys,json,copy,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from app.ai.knowledge import grounded_generation,CitationError
EVIDENCE=[{'id':'DOC1','title':'文化来源','url':'https://culture.gov.cn/article','text':'该场馆的有据文化介绍。'}]
class PlannerRepairTests(unittest.TestCase):
    def context(self,available=True):
        return {'hotel':{'id':'HOTEL-ID','name':'酒店最终名称','address':'最终地址'},'requirements':{'adults':2,'check_in':'2026-10-27','check_out':'2026-10-28'},'candidates':[{'id':'VENUE-ID','name':'公开场馆','address':'最终场馆地址','distance_km':.11}],'hotel_price':{'status':'available' if available else 'unavailable','rooms':[{'name':'标准房','price':286,'currency':'CNY','price_scope':'每间一晚参考价'}] if available else []},'venue_retrieval':[{'id':'VENUE-ID','web':'ok','local':'empty','searched':True}]}
    def run_repair(self,context,second='有据文化介绍[DOC1]'):
        seen=[]
        def model(prompt):
            seen.append(prompt.to_string());return '错误引用[FAKE]' if len(seen)==1 else second
        prompt=ChatPromptTemplate.from_messages([('system','文化事实依据文化证据；结构数据支持真实酒店价格和参考直线距离。'),('human','任务：{data}；允许引用：{citation_rules}')])
        with patch('app.ai.knowledge.model',RunnableLambda(model)):
            result=grounded_generation(prompt,{'data':'旅行策划'},EVIDENCE,repair_context=context)
        return seen,result
    def test_first_and_repair_receive_same_valid_quote_distance_and_identity(self):
        context=self.context();before=copy.deepcopy(context);seen,result=self.run_repair(context)
        self.assertEqual(len(seen),2)
        for prompt in seen:
            self.assertIn(json.dumps(context,ensure_ascii=False),prompt)
            self.assertIn('286',prompt);self.assertIn('0.11',prompt);self.assertIn('最终地址',prompt)
        self.assertEqual(context,before);self.assertEqual(result[1][0]['id'],'DOC1')
        self.assertIn('不能因文化证据未列酒店价或距离就删除',seen[1])
        self.assertIn('不能成为默认可执行行程',seen[1])
        self.assertIn('不出现“修正后结论”',seen[1])
    def test_unknown_price_stays_unknown_in_both_inputs(self):
        context=self.context(False);seen,_=self.run_repair(context)
        for prompt in seen:
            self.assertIn(json.dumps(context,ensure_ascii=False),prompt)
            self.assertNotIn('286',prompt)
        self.assertEqual(context['hotel_price'],{'status':'unavailable','rooms':[]})
        self.assertIn('费用仍未知，不补造价格',seen[1])
    def test_default_three_argument_call_keeps_original_repair_contract(self):
        seen=[]
        def model(prompt):seen.append(prompt.to_string());return '错误[FAKE]' if len(seen)==1 else '文化[DOC1]'
        with patch('app.ai.knowledge.model',RunnableLambda(model)):
            grounded_generation(ChatPromptTemplate.from_template('{question} {citation_rules}'),{'question':'文化问题'},EVIDENCE)
        self.assertEqual(len(seen),2);self.assertNotIn('应用核验结构数据',seen[1])
    def test_context_does_not_register_new_citation_ids_or_add_retry(self):
        seen=[]
        def model(prompt):seen.append(prompt.to_string());return '酒店事实[HOTEL-ID]'
        with patch('app.ai.knowledge.model',RunnableLambda(model)):
            with self.assertRaises(CitationError):grounded_generation(ChatPromptTemplate.from_template('{data} {citation_rules}'),{'data':'任务'},EVIDENCE,repair_context=self.context())
        self.assertEqual(len(seen),2)
if __name__=='__main__':unittest.main()
