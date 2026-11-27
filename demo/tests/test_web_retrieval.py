import sys,time,json,tempfile,unittest,socket
from pathlib import Path
from unittest.mock import patch,MagicMock
from urllib.parse import parse_qs,urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.ai import web_retrieval as web
VENUE={'id':'V1','name':'高桥绒绣馆'}
TEXT='高桥绒绣馆展示绒绣文化与相关技艺的历史材料，绒线通过绣针在网格布上形成色彩丰富的作品。这里的公开资料记录项目文化背景，参观安排需要查看场馆当前公告。'
HTML=('<html><head><title>官方文化介绍</title><meta property="article:published_time" content="2025-04-03T10:00:00+08:00"></head><body><nav>导航不应出现</nav><article><p>'+TEXT*3+'</p></article><script>PRIVATE_SCRIPT do_bad_things()</script></body></html>').encode()
def page(url='https://culture.gov.cn/venue',body=HTML,content_type='text/html; charset=utf-8'):
    return web.Page(url,200,{'content-type':content_type},body)
def rss(url='https://culture.gov.cn/venue',description='未核实摘要不能成为证据'):
    return page('https://cn.bing.com/search',f'<rss><channel><item><title>高桥绒绣馆</title><link>{url}</link><description>{description}</description></item></channel></rss>'.encode(),'text/xml')
def dns(ip):return [(socket.AF_INET,socket.SOCK_STREAM,6,'',(ip,443))]
class WebRetrievalTests(unittest.TestCase):
    def test_private_dns_and_mixed_answers_are_rejected(self):
        for ips in [['127.0.0.1'],['10.0.0.1'],['169.254.169.254'],['::1'],['fc00::1'],['8.8.8.8','192.168.1.2'],['224.0.0.1']]:
            with patch.object(web.socket,'getaddrinfo',return_value=sum((dns(ip) for ip in ips),[])):
                with self.assertRaises(web.UnsafeURL):web._resolve_public_ips('test.example',443,time.monotonic()+2)
        with patch.object(web.socket,'getaddrinfo',return_value=dns('8.8.8.8')):
            self.assertEqual(web._resolve_public_ips('test.example',443,time.monotonic()+2),['8.8.8.8'])
    def test_local_names_credentials_ports_and_schemes_rejected(self):
        for url in ['http://localhost/a','https://thing.local/a','file:///etc/passwd','ftp://public.example/a','https://user:secret@public.example/a','http://public.example:8080/a','https://public.example/\nheader','https://[fe80::1%25eth0]/a']:
            with self.assertRaises(web.UnsafeURL):web._url_parts(url)
    def test_redirect_is_checked_before_connection(self):
        redirect=web.Page('https://culture.gov.cn/start',302,{'location':'http://127.0.0.1/private'},b'')
        def resolution(host,port,deadline):
            if host=='127.0.0.1':raise web.UnsafeURL('private')
            return ['8.8.8.8']
        with patch.object(web,'_resolve_public_ips',side_effect=resolution),patch.object(web,'_request_once',return_value=redirect) as request:
            with self.assertRaises(web.UnsafeURL):web.safe_get('https://culture.gov.cn/start',time.monotonic()+3)
            self.assertEqual(request.call_count,1)
    def test_public_verification_redirect_is_stopped_without_solving(self):
        barrier=web.Page('https://www.sogou.com/web',302,{'location':'/antispider/?from=public'},b'')
        with patch.object(web,'_resolve_public_ips',return_value=['8.8.8.8']),patch.object(web,'_request_once',return_value=barrier) as request:
            with self.assertRaises(web.RetrievalFailure):web.safe_get('https://www.sogou.com/web',time.monotonic()+3)
            self.assertEqual(request.call_count,1)
    def test_every_redirect_has_dns_rechecked_and_loops_are_bounded(self):
        redirect=web.Page('https://culture.gov.cn/start',302,{'location':'/start'},b'')
        with patch.object(web,'_resolve_public_ips',return_value=['8.8.8.8']) as resolve,patch.object(web,'_request_once',return_value=redirect):
            with self.assertRaises(web.RetrievalFailure):web.safe_get('https://culture.gov.cn/start',time.monotonic()+3)
            self.assertEqual(resolve.call_count,4)
    def test_connection_pins_checked_ip_and_preserves_tls_hostname(self):
        response=MagicMock();response.status=200;response.getheaders.return_value=[('Content-Type','text/plain')];response.fp=None;response.read.return_value=b''
        connection=MagicMock();connection.getresponse.return_value=response
        with patch.object(web.http.client,'HTTPSConnection',return_value=connection) as constructor,patch.object(web.socket,'create_connection') as connect:
            web._request_once('https://culture.gov.cn/page','culture.gov.cn',443,'8.8.8.8',time.monotonic()+3,1000)
            self.assertEqual(constructor.call_args.args[0],'culture.gov.cn')
            connection._create_connection(('unchecked.example',443),1)
            connect.assert_called_once_with(('8.8.8.8',443),1,None)
    def test_page_size_header_and_stream_limit(self):
        for headers,chunks in [([('Content-Length','1001')],[b'']),([], [b'x'*1001])]:
            response=MagicMock();response.status=200;response.getheaders.return_value=headers;response.fp=None;response.read.side_effect=chunks
            connection=MagicMock();connection.getresponse.return_value=response
            with patch.object(web.http.client,'HTTPSConnection',return_value=connection):
                with self.assertRaises(web.RetrievalFailure):web._request_once('https://culture.gov.cn/a','culture.gov.cn',443,'8.8.8.8',time.monotonic()+3,1000)
                connection.close.assert_called_once()
    def test_pii_and_query_length_are_cleaned_before_network(self):
        question='我的邮箱 person@example.com 手机 +86 138 1234 5678 token=TOP_SECRET password:BADPASS https://private.invalid/a 文化背景 '+('长'*300)
        observed=[]
        def fetch(url,*args):
            observed.append(url);return page(url,b'<rss><channel/></rss>','text/xml')
        with patch.object(web,'safe_get',side_effect=fetch),patch.object(web,'registered_sources',return_value=[]):
            result=web.retrieve_web(VENUE,question)
        query=parse_qs(urlsplit(next(url for url in observed if '/search?' in url)).query)['q'][0]
        for private in ['person@example.com','138','TOP_SECRET','BADPASS','private.invalid']:self.assertNotIn(private,query)
        self.assertLessEqual(len(query),len(VENUE['name'])+10+120)
        self.assertEqual(result['status'],'empty');self.assertTrue(result['searched'])
    def test_phone_next_to_chinese_and_personal_details_never_reach_search(self):
        observed=[]
        def fetch(url,*args):
            observed.append(url);return page(url,b'<rss><channel/></rss>','text/xml')
        for phone in ['13800000000','+86 138 0000 0000','86-138-0000-0000']:
            question='我的手机号'+phone+'，邮箱foo@example.com，我叫张三家住幸福路88号，想了解体验服务'
            with patch.object(web,'safe_get',side_effect=fetch),patch.object(web,'registered_sources',return_value=[]):web.retrieve_web(VENUE,question)
        for url in observed:
            params=parse_qs(urlsplit(url).query);query=(params.get('q') or params.get('query'))[0]
            for private in ['138','0000','foo@example.com','张三','幸福路']:self.assertNotIn(private,query)
            if 'q' in params:self.assertIn('体验',query)
    def test_dns_concurrency_slots_are_bounded(self):
        slots=MagicMock();slots.acquire.return_value=False
        with patch.object(web,'DNS_SLOTS',slots),patch.object(web.socket,'getaddrinfo') as resolve:
            with self.assertRaises(web.RetrievalFailure):web._resolve_public_ips('culture.gov.cn',443,time.monotonic()+2)
            resolve.assert_not_called()
    def test_search_snippets_never_become_evidence(self):
        def fetch(url,*args):return rss() if '/search?' in url else page(url,b'<html><p>Nothing about the selected venue here.</p></html>')
        with patch.object(web,'safe_get',side_effect=fetch),patch.object(web,'registered_sources',return_value=[]):result=web.retrieve_web(VENUE,'介绍')
        self.assertEqual(result['evidence'],[]);self.assertEqual(result['status'],'empty')
    def test_actual_page_evidence_metadata_and_script_stripping(self):
        def fetch(url,*args):return rss(description='SNIPPET_ONLY_SECRET') if '/search?' in url else page(url)
        with patch.object(web,'safe_get',side_effect=fetch),patch.object(web,'registered_sources',return_value=[]):result=web.retrieve_web(VENUE,'文化背景')
        self.assertEqual(result['status'],'ok');self.assertTrue(result['searched']);e=result['evidence'][0]
        self.assertTrue(e['id'].startswith('WEB-'));self.assertEqual(e['source_type'],'web');self.assertEqual(e['url'],'https://culture.gov.cn/venue')
        self.assertEqual(e['discovery_method'],'public_search');self.assertIn('retrieved_at',e);self.assertEqual(e['published_at'],'2025-04-03T10:00:00+08:00')
        for forbidden in ['PRIVATE_SCRIPT','导航不应出现','SNIPPET_ONLY_SECRET']:self.assertNotIn(forbidden,e['text'])
        self.assertLessEqual(len(e['text']),2500)
        without=web.page_evidence(page(body=('<p>'+TEXT*3+'</p>').encode()),VENUE,'registered_source_fallback')
        self.assertNotIn('published_at',without)
    def test_multi_venue_article_never_borrows_neighbor_services(self):
        article='<article><p>草编文创馆定期举办手工课程，学员可以现场制作草编作品并预约周末活动。</p><h2>高桥绒绣馆</h2><p>'+TEXT*2+'</p><h2>漆栖馆</h2><p>漆栖馆提供漆器手作服务与周末课程，游客可以预约体验特色手工项目。</p></article>'
        evidence=web.page_evidence(page(body=article.encode()),VENUE,'registered_source_fallback')
        self.assertIsNotNone(evidence)
        self.assertIn('高桥绒绣馆',evidence['text'])
        for neighbor in ['草编','漆栖','手工课程','手作服务','周末课程']:self.assertNotIn(neighbor,evidence['text'])
    def test_failed_search_has_honest_registered_source_fallback(self):
        def fetch(url,*args):
            if '/search?' in url:raise web.RetrievalFailure('failed')
            return page(url)
        with patch.object(web,'safe_get',side_effect=fetch),patch.object(web,'registered_sources',return_value=['https://culture.gov.cn/venue']):result=web.retrieve_web(VENUE,'介绍')
        self.assertEqual(result['status'],'ok');self.assertFalse(result['searched']);self.assertEqual(result['evidence'][0]['discovery_method'],'registered_source_fallback')
    def test_budget_failure_and_complete_failure_are_bounded(self):
        with patch.object(web,'TOTAL_BUDGET',0),patch.object(web,'safe_get') as fetch:
            result=web.retrieve_web(VENUE,'介绍');fetch.assert_not_called();self.assertEqual(result['status'],'unavailable')
        with self.assertRaises(web.BudgetExceeded):web._remaining(time.monotonic()-1)
        with patch.object(web,'safe_get',side_effect=OSError('secret network failure')),patch.object(web,'registered_sources',return_value=[]):
            result=web.retrieve_web(VENUE,'介绍');self.assertEqual(result['status'],'unavailable');self.assertNotIn('secret',result['message'])
    def test_max_four_pages_and_no_local_rag_dependency(self):
        links=''.join(f'<item><title>高桥绒绣馆{i}</title><link>https://culture.gov.cn/{i}</link></item>' for i in range(12))
        attempts=[]
        def fetch(url,*args):
            if '/search?' in url:return page(url,('<rss><channel>'+links+'</channel></rss>').encode(),'text/xml')
            if 'sogou.com/web?' in url:return page(url,b'<html></html>')
            attempts.append(url);return page(url,b'<p>Insufficient content.</p>')
        with patch.object(web,'safe_get',side_effect=fetch),patch.object(web,'registered_sources',return_value=['https://culture.gov.cn/fallback']):result=web.retrieve_web(VENUE,'介绍')
        self.assertEqual(len(attempts),4);self.assertEqual(result['evidence'],[])
    def test_sogou_heading_parser_relevance_ad_and_navigation_filtering(self):
        body='<nav><h3><a href="https://evil.example/nav">高桥绒绣馆导航</a></h3></nav><div class="ads"><h3><a href="https://evil.example/ad">高桥绒绣馆广告</a></h3></div><div class="vrwrap"><h3><a href="/link?url=public-result">针尖上的油画 探访<em>高桥绒绣馆</em>——上海热线</a></h3><p>SEARCH_SNIPPET_ONLY</p></div><h3><a href="javascript:alert(1)">高桥绒绣馆</a></h3><h3><a href="https://maps.example/place">高桥绒绣馆地图</a></h3><h3><a href="https://culture.gov.cn/other">其他场馆</a></h3>'
        result=web.parse_sogou(page('https://www.sogou.com/web?query=public',body.encode()),VENUE)
        self.assertEqual(len(result),1);self.assertEqual(result[0]['url'],'https://www.sogou.com/link?url=public-result')
        self.assertNotIn('SEARCH_SNIPPET_ONLY',str(result))
    def test_sogou_discovery_fetches_real_page_instead_of_snippet(self):
        heading='<div class="vrwrap"><h3><a href="https://culture.gov.cn/venue">高桥绒绣馆官方介绍</a></h3><p>SEARCH_SNIPPET_ONLY</p></div>'
        def fetch(url,*args):
            return page(url,heading.encode()) if 'sogou.com/web?' in url else page(url)
        with patch.object(web,'safe_get',side_effect=fetch),patch.object(web,'registered_sources',return_value=[]):result=web.retrieve_web(VENUE,'介绍')
        self.assertEqual(result['status'],'ok');self.assertTrue(result['searched']);self.assertEqual(result['evidence'][0]['discovery_method'],'public_search')
        self.assertNotIn('SEARCH_SNIPPET_ONLY',result['evidence'][0]['text'])
    def test_unrelated_rss_notice_and_pdf_do_not_starve_third_registered_page(self):
        venue={'id':'EXAMPLE','name':'香艺非遗工坊'}
        irrelevant='<rss><channel>'+''.join('<item><title>香字词典</title><link>https://dictionary.example/'+str(i)+'</link><description>香是一个汉字</description></item>' for i in range(3))+'</channel></rss>'
        notice='https://culture.gov.cn/gwk/search/notice'
        pdf='https://culture.gov.cn/document.pdf'
        article='https://news.example/culture/article'
        attempted=[]
        text='香艺非遗工坊依托传统合香文化，展示香材处理和配伍过程。这里的报道介绍文化背景与相关制作技艺，文中没有提供当前开放时段或课程预订保证。'*2
        def fetch(url,*args):
            if 'sogou.com/web?' in url:return page(url,b'<html></html>')
            if '/search?' in url:return page(url,irrelevant.encode(),'text/xml')
            attempted.append(url)
            if url==notice:return page(url,b'<p>Generic government notice without the selected venue.</p>')
            if url==pdf:raise web.RetrievalFailure('public response too large')
            if url==article:return page(url,('<p>'+text+'</p>').encode())
            raise AssertionError('Unrelated dictionary result must not be fetched')
        with patch.object(web,'safe_get',side_effect=fetch),patch.object(web,'registered_sources',return_value=[notice,pdf,article]):result=web.retrieve_web(venue,'文化背景')
        self.assertEqual(result['status'],'ok');self.assertTrue(result['searched'])
        self.assertEqual(set(attempted),{notice,pdf,article});self.assertLessEqual(result['diagnostics']['pages_attempted'],4)
        self.assertEqual(result['diagnostics']['relevant_search_candidates'],0)
        self.assertEqual(result['evidence'][0]['url'],article)
        self.assertEqual(result['evidence'][0]['discovery_method'],'registered_source_fallback')
        self.assertNotIn('香字词典',result['evidence'][0]['text'])
    def test_related_rss_snippet_discovers_new_page_without_registered_sources(self):
        discovery='<rss><channel><item><title>文化馆项目介绍</title><link>https://culture.gov.cn/new-page</link><description>高桥绒绣馆 SNIPPET_UNVERIFIED_COURSE</description></item></channel></rss>'
        def fetch(url,*args):
            if 'sogou.com/web?' in url:return page(url,b'<html></html>')
            return page(url,discovery.encode(),'text/xml') if '/search?' in url else page(url)
        with patch.object(web,'safe_get',side_effect=fetch),patch.object(web,'registered_sources',return_value=[]):result=web.retrieve_web(VENUE,'介绍')
        self.assertEqual(result['status'],'ok');self.assertEqual(result['evidence'][0]['discovery_method'],'public_search')
        self.assertNotIn('SNIPPET_UNVERIFIED_COURSE',result['evidence'][0]['text'])
    def test_reviewed_registered_article_precedes_generic_notice_pdf_and_inference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'data/source').mkdir(parents=True)
            rows={'venues':[{'venue_id':'V1','status':'verified','evidence':[{'title':'name_inference: invented skill','url':'https://culture.gov.cn/inferred','excerpt':'inference only should not have reviewed priority'},{'title':'文化背景官方报道','url':'https://news.example/venue','excerpt':'高桥绒绣馆的已核实公开报道摘录，介绍绒绣文化与制作工艺。'}]}]}
            (root/'data/venue_classification.json').write_text(json.dumps(rows),encoding='utf-8')
            app={'venues':[{'venue_id':'V1','evidence_url':'https://culture.gov.cn/gwk/search/notice','supporting_evidence_urls':'https://culture.gov.cn/file.pdf'}]}
            (root/'data/source/shanghai_ich_venues_app.json').write_text(json.dumps(app),encoding='utf-8')
            with patch.object(web,'DEMO_ROOT',root):sources=web.registered_sources(VENUE)
            self.assertEqual(sources[0],'https://news.example/venue')
            self.assertLess(sources.index('https://culture.gov.cn/inferred'),sources.index('https://culture.gov.cn/file.pdf'))
    def test_source_registry_uses_selected_venue_only_and_filters_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'data/source').mkdir(parents=True)
            (root/'data/venue_classification.json').write_text(json.dumps({'venues':[{'venue_id':'V1','evidence':[{'url':'https://culture.gov.cn/v1'}]},{'venue_id':'OTHER','evidence':[{'url':'https://culture.gov.cn/other'}]}]}),encoding='utf-8')
            (root/'data/source/shanghai_ich_venues_app.json').write_text(json.dumps({'venues':[{'venue_id':'V1','evidence_url':'https://user:secret@culture.gov.cn/unsafe','supporting_evidence_urls':'https://ihchina.cn/article'}]}),encoding='utf-8')
            with patch.object(web,'DEMO_ROOT',root):sources=web.registered_sources(VENUE)
            self.assertEqual(set(sources),{'https://culture.gov.cn/v1','https://ihchina.cn/article'})
if __name__=='__main__':unittest.main()
