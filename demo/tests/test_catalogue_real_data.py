"""Integration acceptance against the shipped public CSV, classifications and images.
Uses an isolated in-memory DB, never local user accounts or credentials.
Run from project root: python -m unittest discover -s demo/tests -p test_catalogue_real_data.py -v
"""
import csv,json,sys,unittest
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.database import Base,get_db,DEMO_ROOT
from app.models import User,Hotel,Venue
from app.auth import get_current_user
from app.catalogue import load_classification,load_images,DISTRICTS
from app.share import create_share_app
from app.retirement import retired_ids

class RealCatalogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot=load_classification();cls.images=load_images()
        cls.rows={}
        for key in ('hotels','venues'):
            with (DEMO_ROOT/f'data/source/{key}_clean.csv').open(encoding='utf-8-sig') as f:cls.rows[key]=list(csv.DictReader(f))
        cls.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
        Base.metadata.create_all(cls.engine);cls.Session=sessionmaker(bind=cls.engine,expire_on_commit=False)
        with cls.Session() as db:
            cls.historical_venue_count=len(cls.rows['venues'])
            cls.rows['venues']=[row for row in cls.rows['venues'] if row['id'] not in retired_ids()]
            for model,key in [(Hotel,'hotels'),(Venue,'venues')]:
                for row in cls.rows[key]:db.add(model(**{**row,'longitude':float(row['longitude']),'latitude':float(row['latitude'])}))
            db.commit()
        def db():
            with cls.Session() as session:yield session
        app.dependency_overrides[get_db]=db
        app.dependency_overrides[get_current_user]=lambda:User(id=9000,username='isolated_acceptance',name='Test',phone='10000000000',password='',role='user',status=1)
        cls.client=TestClient(app)
    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.pop(get_db,None);app.dependency_overrides.pop(get_current_user,None);cls.engine.dispose()
    def test_actual_baseline_filters_and_all_pagination(self):
        self.assertEqual(len(self.rows['hotels']),234);self.assertEqual(self.historical_venue_count,130);self.assertEqual(len(self.rows['venues']),130-len(retired_ids()))
        self.assertEqual(set(self.snapshot['venues']),{r['id'] for r in self.rows['venues']})
        result=self.client.get('/api/catalogue/filters');self.assertEqual(result.status_code,200)
        self.filters=result.json()['data']
        self.assertEqual(len(self.filters['districts']),16);self.assertEqual(len(self.filters['categories']),10)
        expected=Counter(r['district'] for r in self.rows['hotels'])
        for district in self.filters['districts']:
            self.assertEqual(district['count'],expected[district['id']])
            data=self.client.get('/api/hotels',params={'district':district['id'],'page_size':100}).json()['data']
            self.assertEqual(data['total'],expected[district['id']])
        seen=[]
        for page in range(1,12):
            data=self.client.get('/api/venues',params={'page':page,'page_size':12}).json()['data']
            self.assertEqual(data['total'],len(self.rows['venues']));seen.extend(row['id'] for row in data['list'])
        self.assertEqual(len(seen),len(self.rows['venues']));self.assertEqual(len(set(seen)),len(self.rows['venues']))
        unclassified={id for id,item in self.snapshot['venues'].items() if not item['category_ids']}
        self.assertEqual(self.filters['unclassified_count'],len(unclassified))
    def test_actual_category_counts_paging_combined_search_and_membership(self):
        filters=self.client.get('/api/catalogue/filters').json()['data']
        venues={row['id']:row for row in self.rows['venues']}
        for category in filters['categories']:
            id=category['id'];expected={key for key,item in self.snapshot['venues'].items() if id in item['category_ids']}
            self.assertEqual(category['count'],len(expected))
            seen=[]
            for page in range(1,(len(expected)+6)//7+1):
                data=self.client.get('/api/venues',params={'category':id,'page_size':7,'page':page}).json()['data']
                self.assertEqual(data['total'],len(expected));seen.extend(row['id'] for row in data['list'])
            self.assertEqual(set(seen),expected);self.assertEqual(len(seen),len(set(seen)))
            if expected:
                row=venues[sorted(expected)[0]];keyword=row['name'][:2];district=row['district']
                matches={key for key in expected if venues[key]['district']==district and (keyword in venues[key]['name'] or keyword in venues[key]['address'])}
                data=self.client.get('/api/venues',params={'category':id,'keywords':keyword,'district':district,'page_size':100}).json()['data']
                self.assertEqual(data['total'],len(matches));self.assertEqual({v['id'] for v in data['list']},matches)
        multi=[id for id,item in self.snapshot['venues'].items() if len(item['category_ids'])>1]
        self.assertTrue(multi)
        detail=self.client.get('/api/venues/'+multi[0]).json()['data']
        self.assertEqual({x['id'] for x in detail['categories']},set(self.snapshot['venues'][multi[0]]['category_ids']))
    def test_actual_local_and_production_category_images(self):
        share=TestClient(create_share_app())
        for id,image in self.images.items():
            url=image['image_url']
            local=self.client.get(url);production=share.get(url)
            self.assertEqual(local.status_code,200,url)
            self.assertEqual(production.status_code,200,'Production build must include '+url)
            self.assertTrue(local.headers['content-type'].startswith('image/'))
            self.assertTrue(production.headers['content-type'].startswith('image/'))
            self.assertEqual(local.content,production.content)
        for url in ['/category-images/../data/category_images.json','/category-images/..%5cdata%5ccategory_images.json','/data/venue_classification.json']:
            self.assertEqual(share.get(url).status_code,404)
if __name__=='__main__':unittest.main()
