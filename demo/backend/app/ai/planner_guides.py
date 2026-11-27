"""Use completed guide output verbatim in plan stop introductions."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
from datetime import datetime,timezone
import re
from . import guide_stream
from .knowledge import guide_unavailable
from app.venue_operations import is_private_evidence
from app.plan_time import utc_iso

_POOL=ThreadPoolExecutor(max_workers=2,thread_name_prefix='planner-guide')

class GuideEvidenceError(ValueError):
    category='guide_source_validation'

def plan_guide_body(answer):
    """Remove only conversational framing; keep cultural prose and citations."""
    text=str(answer or '').replace('\r\n','\n').strip()
    heading=re.search(r'^#{1,3}\s*(?:文化背景|Cultural background)\s*$',text,re.M|re.I)
    if heading:text=text[heading.start():]
    blocks=re.split(r'\n\s*\n',text)
    if not heading:
        while blocks and re.match(r'^(?:欢迎(?:来到|走进|光临)|Welcome\b|\*{0,2}(?:地址(?=[:：*\s]|$)|Address\b))',blocks[0],re.I):blocks.pop(0)
    invitation=r'^(?:您还想|你还想|您如果愿意|你如果愿意|如果您愿意|如果你愿意|若您愿意|若你愿意|您想进一步|你想进一步|您想了解|你想了解|您更想|你更想|您希望了解|你希望了解|还有什么(?:想|希望)|Would you like\b|What (?:else )?would you like\b|Is there anything(?: else)?\b|May I ask\b|If you(?: would|’d|\x27d)? like\b|Let me know\b|Do you (?:have|want|prefer)\b|Are you (?:interested|planning)\b)'
    while blocks:
        tail=blocks[-1].strip()
        if not re.match(invitation,tail,re.I):break
        conditional=re.match(r'^(?:您如果愿意|你如果愿意|如果您愿意|如果你愿意|若您愿意|若你愿意|If you)',tail,re.I)
        if conditional and not re.search(r'我|\bI (?:can|could|would|will)\b|(?:let|tell|ask) me',tail,re.I):break
        blocks.pop()
    return '\n\n'.join(blocks).strip()

def one_guide(venue,language):
    snapshot={}
    if not guide_stream.SLOTS.acquire(blocking=False):return dict(result=guide_unavailable(language),evidence=[])
    try:
        for event in guide_stream.shared_guide_events(SimpleNamespace(**venue),'',language,on_snapshot=snapshot.update):
            if event['type']=='error':return dict(result=guide_unavailable(language),evidence=[])
        return snapshot or dict(result=guide_unavailable(language),evidence=[])
    except Exception:return dict(result=guide_unavailable(language),evidence=[])
    finally:guide_stream.SLOTS.release()

def generate_plan_guides(venues,language='zh'):
    selected={v['id']:{k:v.get(k,'') for k in ('id','name','address')} for v in venues}
    jobs={id:_POOL.submit(one_guide,v,language) for id,v in selected.items()}
    return {id:job.result() for id,job in jobs.items()}

def guide_attachment(venue_id,snapshot,language):
    result=snapshot['result'];answer=result['answer'];mapping={};evidence=[]
    if result.get('language',language)!=language:raise GuideEvidenceError('Guide language mismatch')
    originals={item['id']:item for item in snapshot.get('evidence',[])}
    for source in result.get('citations',[]):
        raw=originals.get(source['id'])
        if not raw or is_private_evidence(raw):raise GuideEvidenceError('Missing guide evidence')
        owner=raw.get('venue_id') or None
        related=raw.get('related_venue_id') or None
        background=raw.get('kind')=='project_culture' or raw.get('scope') in ('general_project_background','project_background')
        if owner not in (None,venue_id):raise GuideEvidenceError('Foreign guide venue evidence')
        if related not in (None,venue_id):raise GuideEvidenceError('Foreign guide background evidence')
        if background and (related!=venue_id or raw.get('association_basis')!='verified_classification_project_code'):
            raise GuideEvidenceError('Unverified guide project association')
        id='GUIDE-'+venue_id+'-'+sha256(raw['id'].encode()).hexdigest()[:16]
        mapping[raw['id']]=id
        scope='project_background' if background else 'venue_culture'
        provenance={'guide_source_id':raw['id']}
        if background:provenance.update(related_venue_id=related,association_basis=raw['association_basis'])
        evidence.append(dict(id=id,venue_id=venue_id,project_id=raw.get('project_id'),source_type=raw['source_type'],scope=scope,title=raw['title'],url=raw['url'],text=raw['text'],published_at=raw.get('published_at'),retrieved_at=raw.get('retrieved_at'),discovery_method='cultural_guide',provenance=provenance))
    intro=dict(venue_id=venue_id,language=language,status=result['status'],answer=answer,citation_map=mapping,evidence_ids=list(mapping.values()),generated_at=snapshot.get('generated_at') or utc_iso(datetime.now(timezone.utc)))
    if result['status']=='answered' and (not mapping or not any(e['source_type']=='local' for e in evidence)):raise GuideEvidenceError('Guide introduction needs local evidence')
    return intro,evidence
