import csv,json
from functools import lru_cache
from .providers import DEMO
@lru_cache(maxsize=None)
def resources(kind):
    path=DEMO/'data/translations'/({'venue':'venues','hotel':'hotels','project':'ich_projects','organization':'ich_organizations'}.get(kind,kind)+'_en.csv')
    if not path.exists():return {}
    with path.open(encoding='utf-8-sig',newline='') as stream:return {r['id']:r for r in csv.DictReader(stream)}
def resource_display(kind,id,name='',address='',language='zh'):
    row=resources(kind).get(id,{}) if language=='en' else {}
    return dict(id=id,name=(row.get('name_en') or name) if row.get('name')==name else name,address=(row.get('address_en') or address) if row.get('address')==address else address)
def alias_ids(kind,keyword):
    key=keyword.strip().casefold()
    return [id for id,r in resources(kind).items() if key and any(key in r.get(k,'').casefold() for k in ('name','name_en','address','address_en'))]
@lru_cache(maxsize=1)
def english_documents():
    path=DEMO/'data/translations/documents_en.json'
    return {d['id']:d for d in json.loads(path.read_text(encoding='utf-8-sig'))} if path.exists() else {}
@lru_cache(maxsize=1)
def original_documents():
    path=DEMO/'data/knowledge_processed/documents.json'
    return {d['id']:d for d in json.loads(path.read_text(encoding='utf-8-sig'))} if path.exists() else {}
def localize_evidence(evidence,language='zh'):
    if language!='en':return evidence
    mapped=english_documents();originals=original_documents();result=[]
    for e in evidence:
        original=originals.get(e['id']);translated=mapped.get(e['id'])
        # Retrieval intentionally truncates text; require an exact registered prefix
        # plus source identity and ownership before substituting the full translation.
        valid=(e.get('source_type')!='web' and e.get('kind')!='registry' and original and translated
               and e.get('text') and original.get('text','').startswith(e['text'])
               and all(e.get(key)==original.get(key) for key in ('title','url','venue_id','project_id')))
        result.append({**e,**{key:translated[key] for key in ('title','text') if translated.get(key)}} if valid else dict(e))
    return result
