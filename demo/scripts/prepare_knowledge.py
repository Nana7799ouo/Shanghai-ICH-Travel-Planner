"""Reproducible, incremental source import. Never uses final coordinate URLs as culture."""
import argparse
import csv
import hashlib
import html
import json
import re
import shutil
import sys
import time
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

DEMO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(DEMO/'backend'))
from app.retirement import retired_ids
PROJECT=DEMO.parent
RAW=DEMO/'data/knowledge_raw'
PROCESSED=DEMO/'data/knowledge_processed'
NOW=datetime.now(timezone.utc).isoformat()
def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def fetch(url):
    request=urllib.request.Request(url,headers={'User-Agent':'ENT205 academic prototype source verification; public metadata'})
    with urllib.request.urlopen(request,timeout=40) as r:return json.load(r)
def clean(text):return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',text or ''))).strip()
def norm(text):return re.sub(r'[\s（）()·—－-]','',text or '')
def bootstrap_sources():
    """First import copies; subsequent rebuilds use only versioned demo snapshots."""
    source=DEMO/'data/source';source.mkdir(parents=True,exist_ok=True)
    files={
        'shanghai_ich_2026_units_research.csv':PROJECT/'data/research/shanghai_ich_2026_units_research.csv',
        'venues_clean.csv':PROJECT/'data/cleaned_data/venues_clean.csv',
        'shanghai_ich_venues_app.json':PROJECT/'data/processed/shanghai_ich_venues_app.json',
        'shanghai_ich_venue_projects.csv':PROJECT/'data/processed/shanghai_ich_venue_projects.csv',
    }
    for name,origin in files.items():
        if not (source/name).exists():raise RuntimeError('Required bundled source missing: '+name)
    seeds=source/'knowledge_seed_20261022'
    if not seeds.exists():raise RuntimeError('Required bundled knowledge seeds missing')
    write(source/'knowledge_source_manifest.json',dict(imported_at=NOW,files=[dict(file=str(p.relative_to(source)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in source.rglob('*') if p.is_file() and p.name!='knowledge_source_manifest.json']))
    return source
def base_import():
    source=bootstrap_sources()
    registry=list(csv.DictReader((source/'shanghai_ich_2026_units_research.csv').open(encoding='utf-8-sig')))
    projects={}
    for row in registry:
        code=row['project_code_context'];p=projects.setdefault(code,dict(project_id=code,name=row['project_name_context'],category=row['category'],units=[],status='not_attempted',sources=[]))
        p['units'].append(row['source_row_id'])
    for file in (source/'knowledge_seed_20261022').glob('*.json'):
        seed=load(file);sources={s['source_id']:s for s in seed['sources']}
        for card in seed['venues']:
            source=sources[card['source_id']]
            doc=dict(id=card['chunk_id'],venue_id=card['venue_id'],project_id='',title=card['venue_name']+'：'+card['title'],url=source['url'],publisher=source['publisher'],published_on=source.get('published_on'),acquired_at=NOW,kind='venue_culture',text=card['content_summary'],source_record=source,card=card,rights='concise factual paraphrase; no full-page mirror')
            write(RAW/'seeds'/f"{doc['id']}.json",doc)
    if (PROCESSED/'project_coverage.json').exists():
        existing={p['project_id']:p for p in load(PROCESSED/'project_coverage.json')}
        for key in projects:
            if key in existing:projects[key]=existing[key]
    write(PROCESSED/'project_coverage.json',list(projects.values()))
    return projects
def acquire_projects(projects):
    catalog_path=RAW/'official_catalog_metadata.json'
    if catalog_path.exists():catalog=load(catalog_path)
    else:
        catalog=[]
        for page in range(1,10):
            data=fetch(f'https://fy3.dfsz.net/api/DirectoriesList?page={page}&pageSize=100&district=-1&batch=0&type=0&keyword=&level=0')['data']
            records=data['list'];catalog.extend({k:r.get(k) for k in ['id','title','num','typeName','districtName','department']} for r in records)
            if len(records)<100:break
            time.sleep(.3)
        write(catalog_path,catalog)
    for index,p in enumerate(projects.values()):
        aliases={'江南孙氏二胡艺术':'孙文明民间二胡曲及演奏技艺','太极拳（吴氏太极拳）':'太极拳','上海梨膏糖制作技艺':'梨膏糖制作技艺','上海青铜器修复技艺':'青铜器修复技艺','书画摹榻技艺':'书画摹搨技艺','规约习俗（钱氏家训家教）':'钱氏家训及其家教传承','小白龙信俗':'吕巷小白龙'}
        matches=[r for r in catalog if norm(r['title'])==norm(p['name'])]
        if not matches and p['name'] in aliases:
            matches=[r for r in catalog if r['title']==aliases[p['name']] and r['num']==p['project_id']]
            if matches:p['mapping_note']='Official project code matches; registry title variant maps to '+aliases[p['name']]
        # Exact title matching prevents incorrect project-code mappings after additions.
        p['attempted_at']=NOW;p['status']='not_found';p['catalog_matches']=[r['id'] for r in matches]
        for record in matches[:1]:
            out=RAW/'projects'/f"project-{record['id']}.json"
            try:
                if out.exists() and load(out).get('technique_excerpt'):doc=load(out)
                else:
                    url=f"https://fy3.dfsz.net/api/Directories?id={record['id']}"
                    data=fetch(url)['data']
                    abstract=clean(data.get('abstracts'));text=clean(data.get('content')) or abstract
                    sentences=re.split(r'(?<=[。；！？])',text+' '+abstract)
                    background=(abstract or text)[:130]
                    technique=next((s for s in sentences if any(k in s for k in ['技艺','工艺','制作','演奏','唱腔','技法','表演','舞步','针法','雕刻','唱词','曲调','唱法','传唱','口头','讲述','传说','故事','韵律','节奏','造型','笔法','拳法','套路','动作','手法','诊疗','辨证','推拿','针灸','酿造','饮茶','仪式','习俗','珠算','茶艺','插花','掌法','移动','诵经','诵唱','修制','煎','文字联想','谜底','预测','训诫','口口相传','传承方式','法器','药剂'])), '')[:130]
                    doc=dict(id=f"PROJECT-{record['id']}",venue_id='',project_id=p['project_id'],title=data['title'],url=f"https://www.ichshanghai.cn/#type=minglu&id={record['id']}&status=end",api_url=url,publisher='上海市非物质文化遗产保护中心',published_on=data.get('createtime'),acquired_at=NOW,kind='project_culture',background_excerpt=background,technique_excerpt=technique,text='背景摘录：'+background+'\n技艺或文化实践摘录：'+technique,rights='Two short excerpts max260 Chinese characters; full source and personal records not retained')
                    if not background:continue
                    write(out,doc);time.sleep(.35)
                p['status']='background_and_technique' if doc.get('technique_excerpt') else 'background_only';p['sources']=[doc['url']];p['document_id']=doc['id']
            except Exception as exc:p['status']='fetch_failed';p['error_type']=type(exc).__name__
        write(PROCESSED/'project_coverage.json',list(projects.values()))
        if index%20==0:print('projects attempted',index+1,flush=True)
def process():
    docs=[]
    for folder in ['seeds','projects','venues']:
        for path in (RAW/folder).glob('*.json'):
            doc=load(path)
            if doc.get('text') and doc.get('url') and doc.get('venue_id') not in retired_ids():docs.append(doc)
    registry=list(csv.DictReader((DEMO/'data/source/shanghai_ich_2026_units_research.csv').open(encoding='utf-8-sig')))
    grouped={}
    for r in registry:grouped.setdefault(r['project_code_context'],[]).append(r)
    for code,rows in grouped.items():
        r=rows[0]
        text=f"上海市级非遗名录项目：{r['project_name_context']}；项目编号：{code}；门类：{r['category']}。登记保护单位："+'；'.join(dict.fromkeys(x['protection_unit'] for x in rows))+'。保护单位不等于可到访场馆，名录不证明当前体验或预约。'
        docs.append(dict(id='REGISTRY-'+code,venue_id='',project_id=code,title='上海市非遗名录：'+r['project_name_context'],url=r['source_url'],publisher='上海市文化和旅游局',published_on='2026',acquired_at=NOW,kind='registry',text=text,source_sha256=r['source_sha256'],rights='Public registry factual project names, categories and protection organizations'))
    association_rows=list(csv.DictReader((DEMO/'data/source/shanghai_ich_venue_projects.csv').open(encoding='utf-8-sig')))
    associations=[r for r in association_rows if r['venue_id'] not in retired_ids() and r['association_basis'] in ['source_table_recorded','catalogue_recorded'] and r['official_match_status']=='exact_unique']
    write(PROCESSED/'venue_project_associations.json',associations)
    for r in associations:
        docs.append(dict(id='LINK-'+r['venue_id']+'-'+r['official_project_code'],venue_id=r['venue_id'],project_id='',title='场馆与项目关联：'+r['official_project_name'],url=r['evidence_url'],kind='venue_project_link',text='既有有源名录将该场馆与“'+r['official_project_name']+'”关联。仅说明历史名录关联，不证明当前课程、预约或现场活动。',association_project_id=r['official_project_code']))
    dedup={}
    for d in docs:
        d['sha256']=hashlib.sha256(d['text'].encode()).hexdigest();dedup[(d['sha256'],d.get('venue_id',''))]=d
    from app.venue_operations import manifest
    from app.venue_corpus import documents as corpus_documents
    docs=corpus_documents()+list(dedup.values())+manifest().get('documents',[])
    docs=[d for d in docs if d.get('venue_id') not in retired_ids()]
    write(PROCESSED/'documents.json',docs)
    sync_sql(docs,grouped,associations)
    venues=[row for row in csv.DictReader((DEMO/'data/source/venues_clean.csv').open(encoding='utf-8-sig')) if row['id'] not in retired_ids()]
    cards={d['venue_id']:d for d in docs if d.get('venue_id') and d.get('kind')=='venue_culture' and d.get('scope')!='general_project_background'}
    prior=load(DEMO/'data/source/shanghai_ich_venues_app.json')['venues'];prior={v['venue_id']:v for v in prior}
    coverage=[]
    for v in venues:
        vid=v.get('id') or v.get('venue_id');old=prior.get(vid,{})
        # Prior catalogue-derived description is evidence of listing only, not cultural background.
        coverage.append(dict(venue_id=vid,name=v.get('name') or v.get('venue_name'),status='curated_cultural_summary' if vid in cards else 'catalogue_only_no_cultural_text',attempted_at=NOW,attempt='reviewed local curated seed and existing cultural evidence records',existing_evidence_url=old.get('evidence_url'),culture_sources=[cards[vid]['url']] if vid in cards else []))
    if (PROCESSED/'venue_external_attempts.json').exists():
        attempts={r['venue_id']:r for r in load(PROCESSED/'venue_external_attempts.json')}
        for row in coverage:row['external_attempt']=attempts.get(row['venue_id'],{'status':'not_attempted'})
    write(PROCESSED/'venue_coverage.json',coverage)
    write(PROCESSED/'coverage_summary.json',dict(documents=len(docs),venues_total=len(venues),venues_cultural=len(cards),projects=load(PROCESSED/'project_coverage.json'),checked_at=NOW))
    print('documents',len(docs),'cultural venues',len(cards),'/',len(venues),flush=True)
def sync_sql(docs,grouped,associations):
    sys.path.insert(0,str(DEMO/'backend'))
    from app.database import Base,engine,SessionLocal
    from app.ai.knowledge_models import ICHProject,KnowledgeDocument,VenueProjectLink
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for code,rows in grouped.items():
            r=rows[0];db.merge(ICHProject(id=code,name=r['project_name_context'],category=r['category'],registry_source=r['source_url'],protection_units=[dict(source_row_id=x['source_row_id'],name=x['protection_unit'],declaring_area_or_unit=x['declaring_area_or_unit']) for x in rows]))
        for d in docs:
            db.merge(KnowledgeDocument(id=d['id'],title=d['title'],url=d['url'],content_sha256=d['sha256'],source_sha256=d.get('source_sha256',''),kind=d['kind'],text=d['text'],project_id=d.get('project_id',''),venue_id=d.get('venue_id',''),chroma_id=d['id'],provenance={k:d.get(k) for k in ['publisher','published_on','acquired_at','rights','api_url']}|d.get('provenance',{})))
        for r in associations:db.merge(VenueProjectLink(id=r['venue_id']+'-'+r['official_project_code'],venue_id=r['venue_id'],project_id=r['official_project_code'],association_basis=r['association_basis'],evidence_url=r['evidence_url']))
        # A removed unsafe excerpt must also disappear from the inventory.
        db.query(KnowledgeDocument).filter(KnowledgeDocument.id.notin_([d['id'] for d in docs])).delete(synchronize_session=False)
        db.commit()
def index():
    sys.path.insert(0,str(DEMO/'backend'))
    from app.ai.providers import OllamaEmbeddings
    import chromadb
    docs=load(PROCESSED/'documents.json');client=chromadb.PersistentClient(path=str(DEMO/'data/chroma'))
    c=client.get_or_create_collection('shanghai_ich_qwen3_4b_v1',metadata={'hnsw:space':'cosine','embedding_model':'qwen3-embedding:4b'})
    existing=c.get(include=['metadatas']);hashes={i:m.get('sha256') for i,m in zip(existing['ids'],existing['metadatas'])}
    stale=set(existing['ids'])-{d['id'] for d in docs}
    if stale:c.delete(ids=list(stale))
    todo=[d for d in docs if hashes.get(d['id'])!=d['sha256']]
    embed=OllamaEmbeddings()
    for start in range(0,len(todo),8):
        batch=todo[start:start+8];vectors=embed.embed_documents([d['text'] for d in batch])
        c.upsert(ids=[d['id'] for d in batch],documents=[d['text'] for d in batch],embeddings=vectors,metadatas=[{k:d.get(k,'') or '' for k in ['venue_id','project_id','title','url','kind','sha256','scope','visibility']} for d in batch]);print('indexed',start+len(batch),'/',len(todo),flush=True)
    write(PROCESSED/'index_manifest.json',dict(collection=c.name,count=c.count(),model=embed.model,metric='cosine',built_at=NOW))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--acquire',action='store_true');parser.add_argument('--index',action='store_true');args=parser.parse_args()
    projects=base_import()
    if args.acquire:acquire_projects(projects)
    process()
    if args.index:index()
