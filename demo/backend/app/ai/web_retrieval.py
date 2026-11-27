"""Bounded public search and page evidence, independent of local RAG/models.
Search snippets are discovery hints only; evidence always comes from a fetched page.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor,as_completed,TimeoutError as FuturesTimeout
from dataclasses import dataclass
from datetime import datetime,timezone
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from queue import Queue,Empty
from threading import Thread,BoundedSemaphore
from urllib.parse import urlsplit,urlunsplit,urljoin,urlencode
from xml.etree import ElementTree
import http.client,ipaddress,json,re,socket,ssl,time

DEMO_ROOT=Path(__file__).resolve().parents[3]
TOTAL_BUDGET=24.0
MAX_PAGES=4
MAX_PAGE_BYTES=512_000
TRUSTED_DOMAINS=('ihchina.cn','ichshanghai.cn','meet-in-shanghai.net','shobserver.com','jfdaily.com','whb.cn')
SEARCH_ENDPOINTS=('https://cn.bing.com/search','https://www.bing.com/search')
SOGOU_ENDPOINT='https://www.sogou.com/web'
DNS_SLOTS=BoundedSemaphore(8)
class RetrievalFailure(ValueError):pass
class UnsafeURL(RetrievalFailure):pass
class BudgetExceeded(RetrievalFailure):pass

def _remaining(deadline):
    remaining=deadline-time.monotonic()
    if remaining<=0:raise BudgetExceeded('public retrieval time budget exhausted')
    return remaining

def sanitize_question(question):
    text=str(question or '')[:4000]
    text=re.sub(r'https?://\S+',' ',text,flags=re.I)
    text=re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',' ',text)
    text=re.sub(r'(?i)\bBearer\s+\S+|\b(?:sk|pk)-[A-Za-z0-9_-]{8,}|\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+',' ',text)
    text=re.sub(r'(?i)(?:api[_ -]?key|access[_ -]?token|token|password|authorization|cookie|密码|口令|密钥|账号|账户)\s*(?:(?:is)\s+|[=:：为是]\s*)?[^\s，。；;]+',' ',text)
    text=re.sub(r'(?<!\d)\+?\d[\d\s()-]{6,}\d(?!\d)',' ',text)
    return re.sub(r'\s+',' ',text).strip()[:120]

def _url_parts(url):
    if not isinstance(url,str) or len(url)>2048 or any(ord(ch)<33 for ch in url):raise UnsafeURL('invalid public URL')
    try:
        parts=urlsplit(url)
        host=(parts.hostname or '').rstrip('.').lower().encode('idna').decode('ascii')
        port=parts.port or (443 if parts.scheme=='https' else 80)
    except (ValueError,UnicodeError):raise UnsafeURL('invalid public URL')
    if parts.scheme not in ('https','http') or not host or parts.username or parts.password or port!=(443 if parts.scheme=='https' else 80):raise UnsafeURL('unsupported public URL')
    if '%' in host or host=='localhost' or host.endswith(('.localhost','.local','.internal','.lan')):raise UnsafeURL('private hostname')
    clean=urlunsplit((parts.scheme,host,parts.path or '/',parts.query,''))
    return clean,host,port

def _resolve_public_ips(host,port,deadline):
    queue=Queue(maxsize=1)
    if not DNS_SLOTS.acquire(blocking=False):raise RetrievalFailure('public DNS lookup slots busy')
    def resolve():
        try:
            try:queue.put(socket.getaddrinfo(host,port,type=socket.SOCK_STREAM))
            except OSError as error:queue.put(error)
        finally:DNS_SLOTS.release()
    try:Thread(target=resolve,daemon=True).start()
    except RuntimeError:
        DNS_SLOTS.release();raise RetrievalFailure('public DNS worker unavailable')
    try:result=queue.get(timeout=min(2.0,_remaining(deadline)))
    except Empty:raise BudgetExceeded('DNS lookup exceeded budget')
    if isinstance(result,Exception):raise RetrievalFailure('public DNS unavailable')
    addresses=[]
    for item in result:
        try:address=ipaddress.ip_address(item[4][0])
        except ValueError:raise UnsafeURL('invalid resolved address')
        if not address.is_global or address.is_multicast or address.is_reserved or address.is_unspecified:raise UnsafeURL('non-public resolved address')
        if str(address) not in addresses:addresses.append(str(address))
    if not addresses:raise RetrievalFailure('no public DNS address')
    # Prefer IPv4 when present; the connection is pinned to this checked address.
    return sorted(addresses,key=lambda value:':' in value)

@dataclass
class Page:
    url:str
    status:int
    headers:dict
    body:bytes

def _request_once(url,host,port,ip,deadline,max_bytes):
    timeout=min(6.0,_remaining(deadline))
    connection=(http.client.HTTPSConnection(host,port,timeout=timeout,context=ssl.create_default_context()) if url.startswith('https:') else http.client.HTTPConnection(host,port,timeout=timeout))
    # HTTPSConnection retains the original hostname for SNI and certificate checks.
    connection._create_connection=lambda address,timeout,source_address=None:socket.create_connection((ip,port),timeout,source_address)
    try:
        parts=urlsplit(url)
        connection.request('GET',urlunsplit(('','',parts.path or '/',parts.query,'')),headers={'User-Agent':'Mozilla/5.0 (ENT205 public cultural evidence lookup)','Accept':'text/html,application/xhtml+xml,application/rss+xml,application/xml,text/xml,text/plain;q=0.8','Accept-Encoding':'identity'})
        response=connection.getresponse();headers={key.lower():value for key,value in response.getheaders()}
        if response.status in (301,302,303,307,308):return Page(url,response.status,headers,b'')
        length=headers.get('content-length')
        if length and (not length.isdigit() or int(length)>max_bytes):raise RetrievalFailure('public response too large')
        if headers.get('content-encoding','identity').lower() not in ('','identity'):raise RetrievalFailure('compressed response unsupported')
        chunks=[];size=0
        while True:
            remaining=_remaining(deadline)
            if response.fp and getattr(response.fp,'raw',None):
                sock=getattr(response.fp.raw,'_sock',None)
                if sock:sock.settimeout(min(4.0,remaining))
            chunk=response.read(min(16_384,max_bytes-size+1))
            if not chunk:break
            size+=len(chunk)
            if size>max_bytes:raise RetrievalFailure('public response too large')
            chunks.append(chunk)
        return Page(url,response.status,headers,b''.join(chunks))
    finally:connection.close()

def safe_get(url,deadline,max_bytes=MAX_PAGE_BYTES):
    """No proxy/cookies; validate DNS and every redirect before a pinned connection."""
    for hop in range(4):
        clean,host,port=_url_parts(url)
        if any(marker in urlsplit(clean).path.lower() for marker in ('/antispider','/captcha','/verifycode','/passport/login')):
            raise RetrievalFailure('public source requires verification')
        ips=_resolve_public_ips(host,port,deadline)
        page=_request_once(clean,host,port,ips[0],deadline,max_bytes)
        if page.status in (301,302,303,307,308):
            location=page.headers.get('location')
            if not location or hop==3:raise RetrievalFailure('public redirect limit')
            url=urljoin(clean,location)
            continue
        if page.status!=200:raise RetrievalFailure('public page unavailable')
        return page
    raise RetrievalFailure('public redirect limit')

def _decode(page):
    match=re.search(r'charset=[\s\"\']*([\w-]+)',page.headers.get('content-type',''),re.I)
    encoding=match.group(1) if match else 'utf-8'
    if encoding.lower() not in ('utf-8','utf8','gbk','gb2312','gb18030','big5','iso-8859-1'):encoding='utf-8'
    return page.body.decode(encoding,errors='replace')

class BodyParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.skip=0;self.title_mode=False;self.title=[];self.parts=[];self.published_at=None
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag in ('script','style','noscript','nav','footer','header','svg','form'):self.skip+=1
        if tag=='title' and not self.skip:self.title_mode=True
        if tag in ('p','br','div','article','section','li','h1','h2','h3'):self.parts.append('\n')
        if tag=='meta' and (attrs.get('property') or attrs.get('name') or '').lower() in ('article:published_time','datepublished','pubdate','publishdate','publication_date','date'):
            value=(attrs.get('content') or '').strip()
            if re.fullmatch(r'\d{4}-\d{2}-\d{2}(?:[T ][0-9:+.Z-]+)?',value):self.published_at=value
    def handle_endtag(self,tag):
        if tag in ('script','style','noscript','nav','footer','header','svg','form') and self.skip:self.skip-=1
        if tag=='title':self.title_mode=False
        if tag in ('p','div','article','section','li'):self.parts.append('\n')
    def handle_data(self,data):
        if self.skip:return
        if self.title_mode:self.title.append(data)
        else:self.parts.append(data)

def _trusted(url):
    host=(urlsplit(url).hostname or '').lower()
    return host.endswith('.gov.cn') or host=='gov.cn' or any(host==domain or host.endswith('.'+domain) for domain in TRUSTED_DOMAINS)

def parse_search(page):
    # Search descriptions are never included in evidence or treated as verified text.
    try:root=ElementTree.fromstring(page.body)
    except ElementTree.ParseError:raise RetrievalFailure('public search returned no valid RSS')
    if root.tag.split('}')[-1] not in ('rss','feed'):raise RetrievalFailure('public search returned no RSS')
    results=[]
    for item in root.findall('.//item'):
        link=(item.findtext('link') or '').strip();title=(item.findtext('title') or '').strip()
        try:clean,_,_=_url_parts(link)
        except UnsafeURL:continue
        if clean not in {row['url'] for row in results}:results.append({'url':clean,'title':title,'discovery_text':item.findtext('description') or ''})
    return sorted(results[:16],key=lambda row:not _trusted(row['url']))

class SearchHTMLParser(HTMLParser):
    """Only heading anchors are discovery candidates; snippets never become evidence."""
    def __init__(self):
        super().__init__(convert_charrefs=True);self.stack=[];self.anchor=None;self.results=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs);classes=set((attrs.get('class') or '').lower().split())
        blocked=tag in ('script','style','nav','header','footer') or bool(classes & {'ad','ads','advertisement','sponsored','ad-box'}) or 'data-ad' in attrs
        if tag not in ('meta','link','img','br','input','hr','source','wbr'):self.stack.append((tag,blocked))
        if tag=='a' and any(t=='h3' for t,_ in self.stack) and not any(flag for _,flag in self.stack):
            self.anchor={'url':attrs.get('href') or '','text':[]}
    def handle_data(self,data):
        if self.anchor and not any(flag for _,flag in self.stack):self.anchor['text'].append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.anchor:
            self.results.append({'url':self.anchor['url'],'title':''.join(self.anchor['text']).strip()});self.anchor=None
        for index in range(len(self.stack)-1,-1,-1):
            if self.stack[index][0]==tag:
                del self.stack[index:];break

def parse_sogou(page,venue):
    parser=SearchHTMLParser();parser.feed(_decode(page));terms=_name_terms(_get(venue,'name','venue_name'));results=[]
    for row in parser.results:
        title=re.sub(r'\s+',' ',row['title']).strip()
        if not any(term in re.sub(r'\W','',title) for term in terms):continue
        if any(word in title for word in ('地图','百度百科','微博','抖音','小红书')):continue
        try:clean,host,_=_url_parts(urljoin(page.url,row['url']))
        except UnsafeURL:continue
        if host in ('mp.weixin.qq.com','weixin.qq.com') or host.startswith(('map.','maps.','apis.map.')):continue
        if host=='www.sogou.com' and not urlsplit(clean).path.startswith('/link'):continue
        if clean not in {item['url'] for item in results}:results.append({'url':clean,'title':title})
    priority_words=('政府','文旅','非遗保护','上海热线','新民网','上观','文汇','解放日报')
    return sorted(results[:16],key=lambda row:(not _trusted(row['url']),not any(word in row['title'] for word in priority_words)))

def _get(venue,key,alternate=''):
    value=venue.get(key) if isinstance(venue,dict) else getattr(venue,key,None)
    if not value and alternate:value=venue.get(alternate) if isinstance(venue,dict) else getattr(venue,alternate,None)
    return str(value or '')

def registered_sources(venue):
    id=_get(venue,'id','venue_id');ranked={}
    def add(url,rank):
        try:clean,_,_=_url_parts(url)
        except UnsafeURL:return
        path=urlsplit(clean).path.lower()
        if path.endswith(('.pdf','.doc','.docx','.xls','.xlsx')):rank=max(rank,5)
        elif any(marker in path for marker in ('/gwk/search/','/notice/','/tzgg/','/gonggao/')):rank=max(rank,4)
        ranked[clean]=min(rank,ranked.get(clean,99))
    try:
        payload=json.loads((DEMO_ROOT/'data/venue_classification.json').read_text(encoding='utf-8-sig'))
        for row in payload.get('venues',[]):
            if row.get('venue_id')!=id:continue
            for item in row.get('evidence',[]):
                # Metadata ranks existing URLs only. Its excerpt is never returned
                # as web evidence, and inferred labels do not count as reviewed text.
                reviewed=(row.get('status')=='verified' and len(str(item.get('excerpt') or '').strip())>=12 and 'name_inference' not in str(item.get('title') or '').lower())
                add(item.get('url',''),0 if reviewed else 3)
    except (OSError,ValueError,TypeError,AttributeError,KeyError):pass
    try:
        payload=json.loads((DEMO_ROOT/'data/source/shanghai_ich_venues_app.json').read_text(encoding='utf-8-sig'))
        for row in payload.get('venues',[]):
            if row.get('venue_id')==id:
                for key in ('evidence_url','supporting_evidence_urls','program_source_url'):
                    for url in re.findall(r'https?://[^\s,;，；|]+',str(row.get(key) or '')):add(url,1 if key=='evidence_url' else 2)
    except (OSError,ValueError,TypeError,AttributeError,KeyError):pass
    return sorted(ranked,key=lambda url:(ranked[url],not _trusted(url)))

def _name_terms(name):
    primary=re.split(r'[（(]',name)[0]
    values=[name,primary,re.sub(r'^上海市?|^上海','',primary),primary.replace('区博物馆','博物馆'),primary.replace('非遗','')]
    return {re.sub(r'\W','',value) for value in values if len(re.sub(r'\W','',value))>=4}

def related_search_candidates(candidates,venue):
    terms=_name_terms(_get(venue,'name','venue_name'))
    # RSS descriptions help select a page, never supply culture/service evidence.
    return [row for row in candidates if any(term in re.sub(r'\W','',row.get('title','')+' '+row.get('discovery_text','')) for term in terms)]

def page_evidence(page,venue,discovery):
    content_type=page.headers.get('content-type','').split(';')[0].lower()
    if content_type not in ('text/html','application/xhtml+xml','text/plain'):return None
    parser=BodyParser();parser.feed(_decode(page))
    paragraphs=[re.sub(r'\s+',' ',part).strip() for part in ''.join(parser.parts).split('\n')]
    paragraphs=[part for part in paragraphs if len(part)>=25]
    name=_get(venue,'name','venue_name');terms=_name_terms(name)
    matches=[i for i,part in enumerate(paragraphs) if any(term in re.sub(r'\W','',part) for term in terms)]
    if not matches:return None
    # Multi-venue articles often place unrelated workshop/booking claims next to
    # the selected venue. Only paragraphs naming this venue are admissible.
    text='\n'.join(paragraphs[index] for index in matches[:4])[:2500].strip()
    if len(text)<80:return None
    title=re.sub(r'\s+',' ',''.join(parser.title)).strip()[:240] or name
    result={'id':'WEB-'+sha256((page.url+'\n'+text).encode()).hexdigest()[:20].upper(),'title':title,'url':page.url,'text':text,'source_type':'web','kind':'web_page','retrieved_at':datetime.now(timezone.utc).isoformat(),'discovery_method':discovery,'page_verified':True,'source_priority':'official_or_editorial' if _trusted(page.url) else 'other_public','verification_note':'实际读取的公开网页摘录；历史报道或搜索命中不证明当前开放、课程、价格或预约。'}
    if parser.published_at:result['published_at']=parser.published_at
    return result

def retrieve_web(venue,question):
    deadline=time.monotonic()+TOTAL_BUDGET;searched=False;search_completed=False;search_urls=[];evidence=[];attempted=set();page_success=False
    diagnostics={'search_candidates':0,'relevant_search_candidates':0,'registered_candidates':0,'pages_attempted':0,'pages_read':0,'search_failures':0,'failures':{}}
    name=sanitize_question(_get(venue,'name','venue_name')).strip()[:100]
    if not name:return {'evidence':[],'status':'empty','searched':False,'message':'未提供可检索的公开场馆名称。'}
    clean_question=sanitize_question(question)
    # Send only relevant public culture/service terms, never personal names/addresses
    # or arbitrary free-form user text that survived explicit PII redaction.
    vocabulary=('文化背景','历史','技艺','工艺','传承','材料','制作','绒绣','刺绣','皮影','戏曲','表演','体验','课程','预约','开放时间','门票','价格','服务','交通','参观','活动','展览','传承人','来源','保护','特色','history','craft','technique','workshop','booking','opening','ticket','price','service','exhibition')
    terms=' '.join(term for term in vocabulary if term in clean_question.lower())[:120] or '文化背景 技艺'
    query=f'"{name}" 上海 非遗 '+terms
    # Sogou's public HTML currently returns more specific Chinese venue results.
    # This is a normal unauthenticated GET; captcha/JS redirect pages are not solved.
    if deadline-time.monotonic()>3:
        try:
            page=safe_get(SOGOU_ENDPOINT+'?'+urlencode({'query':name}),min(deadline,time.monotonic()+5),MAX_PAGE_BYTES)
            search_urls=parse_sogou(page,venue)
            if search_urls:searched=True;search_completed=True
        except (RetrievalFailure,OSError,http.client.HTTPException,ValueError):diagnostics['search_failures']+=1
    if not search_urls:
        for endpoint in SEARCH_ENDPOINTS:
            if deadline-time.monotonic()<3:break
            try:
                page=safe_get(endpoint+'?'+urlencode({'q':query,'format':'rss'}),min(deadline,time.monotonic()+5),256_000)
                discovered=parse_search(page);searched=True;search_completed=True
                diagnostics['search_candidates']+=len(discovered)
                search_urls=related_search_candidates(discovered,venue)
                if search_urls:break
            except (RetrievalFailure,OSError,http.client.HTTPException,ValueError):
                diagnostics['search_failures']+=1
                continue
    diagnostics['relevant_search_candidates']=len(search_urls)
    if search_urls and diagnostics['search_candidates']==0:diagnostics['search_candidates']=len(search_urls)
    sources=[{'url':url,'method':'registered_source_fallback'} for url in registered_sources(venue)]
    discoveries=[dict(row,method='public_search') for row in search_urls]
    diagnostics['registered_candidates']=len(sources)
    def failure(reason):
        counts=diagnostics['failures'];counts[reason]=counts.get(reason,0)+1
    def fetch(candidate):
        page=safe_get(candidate['url'],deadline)
        item=page_evidence(page,venue,candidate['method'])
        content_type=page.headers.get('content-type','').split(';')[0].lower()
        reason='unsupported_content_type' if content_type not in ('text/html','application/xhtml+xml','text/plain') else 'no_target_paragraph'
        return item,reason
    def fetch_batch(candidates):
        nonlocal page_success
        remaining=[];seen=set()
        for item in candidates:
            if item['url'] not in attempted and item['url'] not in seen:
                remaining.append(item);seen.add(item['url'])
            if len(remaining)>=min(2,MAX_PAGES-len(attempted)):break
        if not remaining or len(attempted)>=MAX_PAGES:return
        attempted.update(item['url'] for item in remaining)
        diagnostics['pages_attempted']=len(attempted)
        pool=ThreadPoolExecutor(max_workers=2)
        futures={pool.submit(fetch,item):item for item in remaining}
        try:
            for future in as_completed(futures,timeout=max(.01,deadline-time.monotonic())):
                try:
                    item,reason=future.result();page_success=True;diagnostics['pages_read']+=1
                    if item and item['url'] not in {old['url'] for old in evidence}:evidence.append(item)
                    elif not item:failure(reason)
                except (RetrievalFailure,OSError,http.client.HTTPException,ValueError) as error:
                    failure('budget_exhausted' if isinstance(error,BudgetExceeded) else 'unsafe_url' if isinstance(error,UnsafeURL) else 'unavailable_or_limited')
        except FuturesTimeout:failure('budget_exhausted')
        finally:pool.shutdown(wait=False,cancel_futures=True)
    try:
        # One genuinely related discovery and one reviewed source both get a chance.
        # Subsequent source slots are filled in small batches: an empty notice or
        # unreadable PDF cannot consume the only fallback slot ahead of a real page.
        first=discoveries[:1]+sources[:1] if discoveries and sources else (discoveries or sources)[:2]
        fetch_batch(first)
        pending=sources+discoveries
        while not evidence and len(attempted)<MAX_PAGES and deadline-time.monotonic()>1:
            batch=[item for item in pending if item['url'] not in attempted]
            if not batch:break
            fetch_batch(batch)
    except (RetrievalFailure,OSError,ValueError):failure('retrieval_unavailable')
    evidence=sorted(evidence,key=lambda item:(not _trusted(item['url']),item['url']))[:6]
    status='ok' if evidence else ('empty' if search_completed or page_success else 'unavailable')
    if evidence:message='已检索并读取公开网页证据。' if any(item['discovery_method']=='public_search' for item in evidence) else '搜索未取得可核验正文，已读取该场馆登记的公开来源。'
    else:message='公开搜索未找到可核验的场馆正文。' if status=='empty' else '公开搜索和来源网页暂不可用。'
    diagnostics['search_status']='ok' if search_completed else 'unavailable'
    return {'evidence':evidence,'status':status,'searched':searched,'message':message,'diagnostics':diagnostics}
