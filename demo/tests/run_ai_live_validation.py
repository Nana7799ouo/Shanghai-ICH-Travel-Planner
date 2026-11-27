"""Opt-in live production-service exercise; sends only travel fields/public evidence.

Creates two persisted planning sessions under an existing administrator for QA.
It does not confirm/submit them; explicit confirmation remains a separate action.
"""
import json
import sys
from pathlib import Path
from datetime import date,timedelta,datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.database import SessionLocal
from app.models import User
from app.ai.router import create,MessageInput
from app.ai.knowledge import validate_citations
root=Path(__file__).resolve().parents[1]
results=[]
with SessionLocal() as db:
    user=db.query(User).filter(User.role=='admin').first()
    if not user:raise RuntimeError('An existing QA administrator is required')
    for index,interests in enumerate([['榫卯','木艺'],['刺绣','织造']]):
        r=dict(hotel_id='JJ1087',check_in=str(date.today()+timedelta(days=1)),check_out=str(date.today()+timedelta(days=2)),adults=2,interests=interests,duration_minutes=180,radius_km=30)
        data=create(MessageInput(message='',requirements=r),db,user)['data']
        result=dict(scenario=index+1,checked_at=datetime.now(timezone.utc).isoformat(),session_id=data['id'],version=data['version'],status=data['status'],trace=data['trace'])
        if data.get('proposal'):
            p=data['proposal'];evidence=[dict(id=k['id'],text=k['text'],title=v['name'],url=next(c['url'] for c in p['citations'] if c['id']==k['id'])) for v in p['venues'] for k in v['knowledge']]
            result['citations']=validate_citations(p['narrative'],evidence)
            result['narrative']=p['narrative']
        results.append(result)
        output=root/'outputs/verification/live-ai-repeat-20261023.json'
        output.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
        print('scenario',index+1,'status',data['status'],'session',data['id'],flush=True)
assert len(results)==2 and all(r['status']=='awaiting_confirmation' for r in results), 'Live production planner did not complete both scenarios'
