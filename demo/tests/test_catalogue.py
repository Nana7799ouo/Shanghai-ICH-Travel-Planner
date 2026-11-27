import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.database import Base,get_db
from app.models import User,Hotel,Venue
from app.auth import hash_password
from app.catalogue import CATEGORY_NAMES,DISTRICTS
import app.catalogue as catalogue
from app.share import create_share_app

class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.classification=self.root/'venue_classification.json';self.images=self.root/'category_images.json'
        taxonomy=[{'id':id,'name':name,'order':order} for order,(id,name) in enumerate(CATEGORY_NAMES.items(),1)]
        rows=[{'venue_id':id,'category_ids':ids,'status':status,'basis':'test fixture','evidence':[],'project_codes':[]} for id,ids,status in [('v1',['music','opera'],'verified'),('v2',['music'],'provisional'),('v3',[],'unresolved'),('v5',['music'],'verified')]]
        self.classification.write_text(json.dumps({'version':'test','generated_at':'2026-10-25','categories':taxonomy,'venues':rows}),encoding='utf-8')
        self.images.write_text(json.dumps({'schema_version':1,'categories':[{'id':id,'image_url':f'/category-images/{id}.jpg','image_alt':name,'image_credit':'test fixture','image_source_url':''} for id,name in CATEGORY_NAMES.items()]}),encoding='utf-8')
        self.patches=[patch.object(catalogue,'CLASSIFICATION_PATH',self.classification),patch.object(catalogue,'IMAGE_METADATA_PATH',self.images)]
        for item in self.patches:item.start()
        self.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
        Base.metadata.create_all(self.engine);self.Session=sessionmaker(bind=self.engine,expire_on_commit=False)
        def db():
            with self.Session() as session:yield session
        app.dependency_overrides[get_db]=db
        with self.Session() as db:
            db.add(User(username='catalogueuser',password=hash_password('catalogue-password'),name='User',phone='13800000000',role='user',status=1))
            for id,district,status in [('h1','黄浦区',1),('h2','黄浦区',1),('h3','徐汇区',1),('h4','黄浦区',0)]:db.add(Hotel(id=id,name=id,address='上海',district=district,longitude=121,latitude=31,status=status))
            for id,status in [('v1',1),('v2',1),('v3',1),('v4',1),('v5',0)]:db.add(Venue(id=id,name='场馆'+id,address='上海',district='黄浦区',longitude=121,latitude=31,status=status))
            db.commit()
        self.client=TestClient(app)
        r=self.client.post('/api/auth/login',json={'username':'catalogueuser','password':'catalogue-password'})
        self.headers={'Authorization':'Bearer '+r.json()['data']['token']}
    def tearDown(self):
        app.dependency_overrides.clear();self.engine.dispose()
        for item in self.patches:item.stop()
        self.tmp.cleanup()
    def test_filters_district_counts_and_unique_category_memberships(self):
        self.assertEqual(self.client.get('/api/catalogue/filters').status_code,401)
        r=self.client.get('/api/catalogue/filters',headers=self.headers)
        self.assertEqual(r.status_code,200)
        data=r.json()['data'];districts=data['districts'];categories={x['id']:x for x in data['categories']}
        self.assertEqual([x['name'] for x in districts],list(DISTRICTS))
        self.assertEqual(districts[0]['count'],2)
        self.assertEqual(districts[1]['count'],1)
        self.assertEqual(categories['music']['count'],2)
        self.assertEqual(categories['opera']['count'],1)
        self.assertEqual(data['unclassified_count'],2)
        self.assertEqual(self.client.get('/api/hotels?district=黄浦区',headers=self.headers).json()['data']['total'],2)
        self.assertEqual(self.client.get('/api/admin/hotels',headers=self.headers).status_code,403)
    def test_category_pagination_multimembership_and_all_union(self):
        first=self.client.get('/api/venues?category=music&page_size=1',headers=self.headers).json()['data']
        second=self.client.get('/api/venues?category=music&page_size=1&page=2',headers=self.headers).json()['data']
        self.assertEqual(first['total'],2)
        self.assertEqual(first['list'][0]['id'],'v1');self.assertEqual(second['list'][0]['id'],'v2')
        self.assertEqual({x['id'] for x in first['list'][0]['categories']},{'music','opera'})
        opera=self.client.get('/api/venues?category=opera',headers=self.headers).json()['data']
        self.assertEqual(opera['total'],1)
        union=self.client.get('/api/venues?category=music,opera&page_size=1&page=2',headers=self.headers).json()['data']
        self.assertEqual(union['total'],2);self.assertEqual(union['list'][0]['id'],'v2')
        self.assertEqual(self.client.get('/api/venues?category=music,unknown',headers=self.headers).status_code,422)
        allvenues=self.client.get('/api/venues',headers=self.headers).json()['data']
        self.assertEqual(allvenues['total'],4)
        self.assertEqual(len({x['id'] for x in allvenues['list']}),4)
        detail=self.client.get('/api/venues/v1',headers=self.headers).json()['data']
        self.assertEqual(detail['classification_status'],'verified')
        self.assertEqual(len(detail['categories']),2)
        new=self.client.get('/api/venues/v4',headers=self.headers).json()['data']
        self.assertEqual(new['categories'],[]);self.assertEqual(new['classification_status'],'unclassified')
        unresolved=self.client.get('/api/venues/v3',headers=self.headers).json()['data']
        self.assertEqual(unresolved['classification_status'],'unresolved')
        self.assertEqual(self.client.get('/api/venues?category=unknown',headers=self.headers).status_code,422)
        self.assertEqual(self.client.get('/api/venues?category=music&keywords=v2',headers=self.headers).json()['data']['total'],1)
    def test_missing_or_corrupt_classification_never_fabricates(self):
        for content in [None,'{broken',json.dumps({'categories':[],'venues':[]})]:
            if content is None:self.classification.unlink(missing_ok=True)
            else:self.classification.write_text(content,encoding='utf-8')
            self.assertEqual(self.client.get('/api/catalogue/filters',headers=self.headers).status_code,503)
            self.assertEqual(self.client.get('/api/venues?category=music',headers=self.headers).status_code,503)
            self.assertEqual(self.client.get('/api/venues?category=unknown',headers=self.headers).status_code,422)
            data=self.client.get('/api/venues',headers=self.headers).json()['data']
            self.assertEqual(data['total'],4)
            self.assertTrue(all(x['categories']==[] and x['classification_status']=='unavailable' for x in data['list']))
    def test_missing_images_and_production_image_path_security(self):
        self.images.unlink()
        self.assertEqual(self.client.get('/api/catalogue/filters',headers=self.headers).status_code,503)
        dist=self.root/'dist';(dist/'category-images').mkdir(parents=True)
        (dist/'index.html').write_text('<title>test</title>',encoding='utf-8')
        (dist/'category-images/music.jpg').write_bytes(b'test-image')
        (dist/'category-images/private.json').write_text('PRIVATE',encoding='utf-8')
        client=TestClient(create_share_app(dist))
        r=client.get('/category-images/music.jpg')
        self.assertEqual(r.status_code,200);self.assertIn('image/jpeg',r.headers['content-type'])
        for path in ['/category-images/private.json','/category-images/%2e%2e/private.json','/category-images/..%5cprivate.json','/data/category_images.json']:
            self.assertEqual(client.get(path).status_code,404,path)
if __name__=='__main__':unittest.main()
