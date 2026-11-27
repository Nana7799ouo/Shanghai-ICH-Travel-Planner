import sys,json,tempfile,shutil,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,select,func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import DEMO_ROOT,Base,SessionLocal
from app.models import Hotel,Venue,User
from app.retirement import retired_ids
from app.spatial import nearest_links
import app.import_data as importer
from app.main import app
from app.database import get_db
from app.auth import get_current_user

class RetirementTests(unittest.TestCase):
    def test_physical_removal_and_map_consistency(self):
        retired=retired_ids();self.assertEqual(len(retired),5)
        with SessionLocal() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Hotel)),234)
            self.assertEqual(db.scalar(select(func.count()).select_from(Venue)),125)
            self.assertFalse(list(db.scalars(select(Venue).where(Venue.id.in_(retired)))))
        project=json.loads((DEMO_ROOT/'data/map/shanghai.geolibre.json').read_text(encoding='utf-8'))
        self.assertEqual([len(layer['geojson']['features']) for layer in project['layers']],[234,125,283])
        self.assertTrue(all(feature['properties'].get('id') not in retired and feature['properties'].get('venue_id') not in retired for layer in project['layers'] for feature in layer['geojson']['features']))
    def test_startup_never_resurrects_retired_source_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            local=Path(tmp);shutil.copytree(DEMO_ROOT/'data/source',local/'data/source')
            shutil.copy2(DEMO_ROOT/'data/retired_venues.json',local/'data/retired_venues.json')
            shutil.copy2(DEMO_ROOT/'data/venue_identity_updates.json',local/'data/venue_identity_updates.json')
            engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
            session=sessionmaker(bind=engine,expire_on_commit=False)
            with patch.object(importer,'DEMO_ROOT',local),patch.object(importer,'engine',engine),patch.object(importer,'SessionLocal',session):
                importer.initialize_data();importer.initialize_data()
                with session() as db:
                    self.assertEqual(db.scalar(select(func.count()).select_from(Venue)),125)
                    self.assertIn('淞南公园',db.get(Venue,'SHV-5B0EBC476F').address)
                    self.assertFalse(list(db.scalars(select(Venue).where(Venue.id.in_(retired_ids())))))
                self.assertEqual(len(json.loads((local/'data/map/shanghai.geolibre.json').read_text(encoding='utf-8'))['layers'][1]['geojson']['features']),125)
            engine.dispose()
    def test_nearest_algorithm_matches_original_and_reassigns(self):
        source=json.loads((DEMO_ROOT/'data/source/ShangHai_Browser.geolibre.json').read_text(encoding='utf-8'))
        hotels=source['layers'][0]['geojson']['features'];venues=source['layers'][1]['geojson']['features']
        original=next(layer for layer in source['layers'] if '连线' in layer['name'])['geojson']['features']
        pair=lambda feature:(feature['properties']['hotel_id'],feature['properties']['venue_id'])
        regenerated=nearest_links(hotels,venues)
        self.assertEqual({pair(f) for f in regenerated},{pair(f) for f in original})
        self.assertEqual(len(regenerated),287)
        active=[v for v in venues if v['properties']['id'] not in retired_ids()]
        regenerated=nearest_links(hotels,active)
        self.assertEqual(len(regenerated),283)
        self.assertTrue(any(pair(f) not in {pair(old) for old in original} for f in regenerated))
    def test_retired_guide_and_admin_recreation_are_denied(self):
        client=TestClient(app)
        app.dependency_overrides[get_current_user]=lambda:User(id=9999,username='isolated',password='',name='Test',phone='10000000000',role='admin',status=1)
        try:
            for id in retired_ids():
                self.assertEqual(client.get('/api/venues/'+id).status_code,404)
                from app.venue_identity import canonical_id
                if canonical_id(id)==id:self.assertEqual(client.post('/api/ai/venue-guide',json={'venue_id':id,'venue_name':'退役'}).status_code,404)
                self.assertEqual(client.post('/api/admin/venues',json={'id':id,'name':'退役','address':'上海','longitude':121,'latitude':31}).status_code,409)
        finally:app.dependency_overrides.pop(get_current_user,None)
    def test_retired_retrieval_short_circuits_without_models(self):
        from app.ai.knowledge import retrieve
        with patch('app.ai.knowledge.collection',side_effect=AssertionError('must not read vector collection')):
            self.assertEqual(retrieve('test',venue_id=next(iter(retired_ids()))),[])
if __name__=='__main__':unittest.main()
