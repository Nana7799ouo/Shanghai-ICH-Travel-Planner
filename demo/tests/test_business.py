import unittest, sys, tempfile, json, hashlib
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.database import Base,get_db,DEMO_ROOT
from app.models import User,Hotel,Venue
from app.auth import hash_password
class BusinessTests(unittest.TestCase):
    def setUp(self):
        self.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session=sessionmaker(bind=self.engine,expire_on_commit=False)
        def db():
            with self.Session() as session: yield session
        app.dependency_overrides[get_db]=db
        self.client=TestClient(app)
        with self.Session() as db:
            db.add(User(username='admin',password=hash_password('secure-admin-pass'),name='Admin',phone='13800000000',role='admin',status=1))
            db.add(Hotel(id='testhotel',name='测试酒店',address='上海',district='黄浦区',longitude=121,latitude=31))
            db.commit()
    def tearDown(self):
        app.dependency_overrides.clear(); self.engine.dispose()
    def token(self,username='user',password='secure-user-pass'):
        if username=='user': self.client.post('/api/auth/register',json={'username':username,'password':password,'name':'用户','phone':'13800000001'})
        r=self.client.post('/api/auth/login',json={'username':username,'password':password})
        return {'Authorization':'Bearer '+r.json()['data']['token']}
    def test_required_phone_and_escalation(self):
        body={'username':'bob','password':'secure-pass','name':'Bob'}
        self.assertEqual(self.client.post('/api/auth/register',json=body).status_code,422)
        body.update(phone='13800000000',role='admin')
        self.assertEqual(self.client.post('/api/auth/register',json=body).status_code,422)
        self.assertEqual(self.client.get('/api/hotels').status_code,401)
        h=self.token()
        self.assertEqual(self.client.get('/api/admin/users',headers=h).status_code,403)
        self.assertEqual(self.client.patch('/api/auth/me',headers=h,json={'role':'admin'}).status_code,422)
    def test_password_invalidates_tokens_and_profile(self):
        h=self.token()
        self.assertEqual(self.client.patch('/api/auth/me',headers=h,json={'phone':None}).status_code,422)
        self.assertEqual(self.client.post('/api/auth/password',headers=h,json={'old_password':'wrong','new_password':'new-password'}).status_code,400)
        self.assertEqual(self.client.post('/api/auth/password',headers=h,json={'old_password':'secure-user-pass','new_password':'new-password'}).status_code,200)
        self.assertEqual(self.client.get('/api/auth/me',headers=h).status_code,401)
        self.assertEqual(self.client.post('/api/auth/login',json={'username':'user','password':'new-password'}).status_code,200)
    def test_admin_crud_soft_delete_pagination(self):
        h=self.token('admin','secure-admin-pass')
        body={'id':'newvenue','name':'测试场馆','address':'黄浦区','longitude':121.4,'latitude':31.2}
        self.assertEqual(self.client.post('/api/admin/venues',headers=h,json=body).status_code,200)
        self.assertEqual(self.client.patch('/api/admin/venues/newvenue',headers=h,json={'name':'改名'}).status_code,200)
        self.assertEqual(self.client.get('/api/venues?keywords=改名',headers=h).json()['data']['total'],1)
        self.assertEqual(self.client.delete('/api/admin/venues/newvenue',headers=h).status_code,200)
        self.assertEqual(self.client.get('/api/venues/newvenue',headers=h).status_code,404)
        self.assertEqual(self.client.get('/api/admin/venues',headers=h).json()['data']['total'],1)
    def test_map_and_hashes(self):
        from app.import_data import generate_map, prepare_sources
        generate_map(prepare_sources())
        p=json.loads((DEMO_ROOT/'data/map/shanghai.geolibre.json').read_text(encoding='utf-8'))
        from app.retirement import retired_ids
        self.assertEqual([len(x['geojson']['features']) for x in p['layers']][:2],[234,130-len(retired_ids())])
        self.assertTrue(all(feature['properties'].get('id') not in retired_ids() and feature['properties'].get('venue_id') not in retired_ids() for layer in p['layers'] for feature in layer['geojson']['features']))
        self.assertTrue(all(x['visible'] for x in p['layers']))
        m=json.loads((DEMO_ROOT/'data/source/final_address_version.json').read_text(encoding='utf-8'))
        for x in m['files']: self.assertEqual(hashlib.sha256((DEMO_ROOT/'data/source'/x['path']).read_bytes()).hexdigest(),x['sha256'])
        r=self.client.get('/map/shanghai.geolibre.json',headers={'Origin':'https://web.geolibre.app'})
        self.assertEqual(r.headers['access-control-allow-origin'],'https://web.geolibre.app')
    def test_preflight_and_user_admin_boundaries(self):
        r=self.client.options('/map/shanghai.geolibre.json',headers={'Origin':'https://web.geolibre.app','Access-Control-Request-Method':'GET','Access-Control-Request-Private-Network':'true'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers['access-control-allow-private-network'],'true')
        self.assertEqual(self.client.options('/api/hotels',headers={'Origin':'https://web.geolibre.app','Access-Control-Request-Method':'GET'}).status_code,400)
        h=self.token('admin','secure-admin-pass')
        self.assertEqual(self.client.patch('/api/admin/users/1',headers=h,json={'role':'user'}).status_code,400)
        self.assertEqual(self.client.patch('/api/admin/users/1',headers=h,json={'status':0}).status_code,400)
        self.assertEqual(self.client.patch('/api/admin/users/1',headers=h,json={'status':None}).status_code,422)
    def test_price_parser_property_capacity_dates_and_finite_values(self):
        from app.prices import parse_rooms
        rate={'sellingRate':680,'liveRule':{'arriveDateTimeStr':'2026-10-23 14:00'}}
        room={'innId':'test','maxCheckIn':'2','roomTypeName':{'0':'标准房'},'rate':[rate]}
        payload={'success':True,'data':[room],'_check_in':'2026-10-23'}
        self.assertEqual(len(parse_rooms(payload,'test',2,'https://example.com',1)),1)
        self.assertEqual(parse_rooms(payload,'other',2,'url',1),[])
        self.assertEqual(len(parse_rooms(payload,'test',3,'url',1)),1)  # Total party size is not per-room occupancy.
        payload['_check_in']='2026-10-24'
        self.assertEqual(parse_rooms(payload,'test',2,'url',1),[])
        payload['_check_in']='2026-10-23';rate['sellingRate']=float('nan')
        self.assertEqual(parse_rooms(payload,'test',2,'url',1),[])
    def test_official_room_fixture_bookability_and_capacity(self):
        from app.prices import parse_rooms
        payload=json.loads((DEMO_ROOT/'data/source/rooms_live_sample.json').read_text(encoding='utf-8'))
        payload['_check_in']='2026-10-23';payload['_check_out']='2026-10-24'
        rooms=parse_rooms(payload,'JJ1087',2,'https://hotel.bestwehotel.com',1)
        self.assertEqual(len(rooms),4)
        self.assertEqual({r['conditions']['room_type_code'] for r in rooms},{'JJS','SHS'})
        self.assertTrue(all(r['price']>=3312 for r in rooms))
        # Ordinary rooms include historical amounts but bookingType2 is unavailable.
        ordinary=next(r for r in payload['data'] if r['roomTypeCode']=='NWD')
        self.assertTrue(all(str(rate['bookingType'])=='2' for rate in ordinary['rate']))
        self.assertEqual(len(parse_rooms(payload,'JJ1087',5,'url',1)),4)
        payload['_check_out']='2026-10-25'
        self.assertEqual(parse_rooms(payload,'JJ1087',2,'url',1),[])
    def test_startup_uses_self_contained_sources_and_rejects_corruption(self):
        import shutil
        import app.import_data as importer
        with tempfile.TemporaryDirectory() as temporary:
            local=Path(temporary)/'isolated_demo'
            shutil.copytree(DEMO_ROOT/'data/source',local/'data/source')
            # Parent has no project data/geolibre; full initialization must still work.
            with patch.object(importer,'DEMO_ROOT',local),patch.object(importer,'engine',self.engine),patch.object(importer,'SessionLocal',self.Session):
                importer.initialize_data()
                self.assertTrue((local/'data/map/shanghai.geolibre.json').is_file())
                with self.Session() as db:
                    self.assertIsNotNone(db.get(Hotel,'JJ1087'))
                target=local/'data/source/hotels_clean.csv'
                target.write_bytes(target.read_bytes()+b'corruption')
                with self.assertRaisesRegex(RuntimeError,'hash mismatch'):
                    importer.initialize_data()
                self.assertTrue(target.read_bytes().endswith(b'corruption'))
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaisesRegex(RuntimeError,'copies missing'):
                importer.prepare_sources(Path(empty)/'demo')
    def test_prices_invalid_conditions(self):
        h=self.token()
        r=self.client.post('/api/hotels/testhotel/prices',headers=h,json={'check_in':'2020-01-01','check_out':'2020-01-02','adults':2})
        self.assertEqual(r.status_code,422)
if __name__=='__main__':unittest.main()
