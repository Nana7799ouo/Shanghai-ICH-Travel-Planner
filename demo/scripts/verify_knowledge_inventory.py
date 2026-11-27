"""Assert source text -> SQLite -> Chroma correspondence after indexing."""
import sys
from pathlib import Path
from prepare_knowledge import DEMO,PROCESSED,load,write,NOW
sys.path.insert(0,str(DEMO/'backend'))
from app.database import SessionLocal
from app.ai.knowledge_models import KnowledgeDocument,ICHProject,VenueProjectLink
import chromadb
docs=load(PROCESSED/'documents.json')
collection=chromadb.PersistentClient(path=str(DEMO/'data/chroma')).get_collection('shanghai_ich_qwen3_4b_v1')
indexed=collection.get(include=['metadatas']);vectors={i:m for i,m in zip(indexed['ids'],indexed['metadatas'])}
with SessionLocal() as db:
    inventory={r.id:r for r in db.query(KnowledgeDocument).all()}
    assert set(inventory)=={d['id'] for d in docs}==set(vectors)
    for d in docs:
        assert inventory[d['id']].content_sha256==d['sha256']==vectors[d['id']]['sha256']
        assert inventory[d['id']].chroma_id==d['id']
    result=dict(status='passed',checked_at=NOW,documents=len(docs),projects=db.query(ICHProject).count(),registry_unit_rows=sum(len(p.protection_units) for p in db.query(ICHProject)),venue_project_links=db.query(VenueProjectLink).count(),collection=collection.name,metric=collection.metadata['hnsw:space'],source_sql_chroma_id_and_hash_match=True)
write(DEMO/'outputs/verification/knowledge-inventory.json',result)
print(result)
