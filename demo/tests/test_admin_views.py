import sys,json,tempfile,sqlite3,unittest
from contextlib import closing
from pathlib import Path
from datetime import datetime,date,timedelta,timezone
from unittest.mock import patch,AsyncMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,select,func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.database import Base,get_db,SessionLocal
from app.auth import get_current_user
from app.models import User,Hotel,Venue
from app.ai.planner import Plan,PlanningSession,build_graph
from app.ai.router import confirm,Confirmation
from app.migrations import migrate_plan_created_at
from app.plan_time import utc_iso
import app.catalogue as catalogue

class AdminViewTests(unittest.TestCase):
    def setUp(self):
        self.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
        Base.metadata.create_all(self.engine);self.Session=sessionmaker(bind=self.engine,expire_on_commit=False)
        self.user=User(id=1,username='test',password='',name='Test',phone='10000000000',role='admin',status=1)
        def db():
            with self.Session() as session:yield session
        app.dependency_overrides[get_db]=db;app.dependency_overrides[get_current_user]=lambda:self.user
        self.tmp=tempfile.TemporaryDirectory();path=Path(self.tmp.name)/'classification.json'
        path.write_text(json.dumps({'categories':[{'id':id,'name':name,'order':i} for i,(id,name) in enumerate(catalogue.CATEGORY_NAMES.items())],'venues':[{'venue_id':'v1','category_ids':['music','opera'],'status':'verified'},{'venue_id':'v2','category_ids':['music'],'status':'verified'},{'venue_id':'v3','category_ids':['opera'],'status':'verified'}]}),encoding='utf-8')
        self.classpatch=patch.object(catalogue,'CLASSIFICATION_PATH',path);self.classpatch.start()
        with self.Session() as db:
            for id,district,name in [('hA','徐汇区','A'),('hH','黄浦区','Z'),('hH2','黄浦区','A'),('hX','未登记区','A')]:db.add(Hotel(id=id,name=name,address='上海',district=district,longitude=121,latitude=31))
            for id,district in [('v1','黄浦区'),('v2','徐汇区'),('v3','黄浦区')]:db.add(Venue(id=id,name=id,address='上海',district=district,longitude=121,latitude=31))
            for id,stamp in [('before','2026-10-24T15:59:59.999999+00:00'),('start','2026-10-24T16:00:00+00:00'),('middle','2026-10-25T08:00:00+00:00'),('endA','2026-10-25T15:59:59.999999+00:00'),('endB','2026-10-25T15:59:59.999999+00:00'),('next','2026-10-25T16:00:00+00:00'),('legacy',None)]:
                db.add(Plan(id=id,user_id=1,session_id=id,version=1,content={'title':id,'id':'spoof','user_id':999,'created_at':'spoof'},created_at=stamp))
            db.commit()
        self.client=TestClient(app)
    def tearDown(self):
        app.dependency_overrides.clear();self.classpatch.stop();self.tmp.cleanup();self.engine.dispose()
    def test_district_sort_filters_and_category_failure_boundaries(self):
        data=self.client.get('/api/admin/hotels').json()['data'];self.assertEqual([x['id'] for x in data['list']],['hH2','hH','hA','hX'])
        self.assertEqual(self.client.get('/api/admin/hotels?category=music').status_code,422)
        data=self.client.get('/api/admin/venues?district=黄浦区&category=music&keywords=v1').json()['data']
        self.assertEqual(data['total'],1);self.assertEqual(len(data['list'][0]['categories']),2)
        self.assertEqual(self.client.get('/api/admin/venues?category=bad').status_code,422)
        with patch.object(catalogue,'CLASSIFICATION_PATH',Path(self.tmp.name)/'missing.json'):
            self.assertEqual(self.client.get('/api/admin/venues?category=music').status_code,503)
            self.assertEqual(self.client.get('/api/admin/venues').status_code,200)
    def test_beijing_day_range_invalid_input_and_legacy_null(self):
        data=self.client.get('/api/admin/plans?start_date=2026-10-25&end_date=2026-10-25').json()['data']
        self.assertEqual({x['id'] for x in data['list']},{'start','middle','endA','endB'})
        self.assertEqual(self.client.get('/api/admin/plans?start_date=2026-10-24&end_date=2026-10-25').json()['data']['total'],5)
        self.assertEqual(self.client.get('/api/admin/plans?end_date=2026-10-24').json()['data']['total'],1)
        for query in ['start_date=2026-10-26&end_date=2026-10-25','start_date=2026-2-01','end_date=invalid','start_date=0001-01-01','end_date=9999-12-31']:
            self.assertEqual(self.client.get('/api/admin/plans?'+query).status_code,422)
        data=self.client.get('/api/admin/plans').json()['data']
        self.assertEqual(data['list'][-1]['id'],'legacy');self.assertIsNone(data['list'][-1]['created_at'])
        middle=next(x for x in data['list'] if x['id']=='middle');self.assertEqual(middle['user_id'],1);self.assertTrue(middle['created_at'].endswith('+00:00'))
    def test_stable_newest_pagination_and_admin_permissions(self):
        ids=[]
        for page in range(1,5):ids.extend(x['id'] for x in self.client.get('/api/admin/plans',params={'page':page,'page_size':2}).json()['data']['list'])
        self.assertEqual(ids,['next','endB','endA','middle','start','before','legacy']);self.assertEqual(len(set(ids)),7)
        self.user.role='user'
        for url in ['/api/admin/plans','/api/admin/venues','/api/admin/hotels']:self.assertEqual(self.client.get(url).status_code,403)
        self.assertEqual(self.client.get('/api/plans').status_code,200)
    def test_confirmation_preserves_generation_time_or_unknown(self):
        with self.Session() as db:
            for id,stamp in [('known','2026-10-25T06:07:08+00:00'),('unknown',None)]:
                state={'status':'awaiting_confirmation','proposal':{'title':'Draft'},'candidates':[]}
                if stamp:state['created_at']=stamp
                row=PlanningSession(id=id,user_id=1,state=state,version=1);db.add(row);db.commit()
                confirm(id,Confirmation(confirm=True,version=1),db,self.user)
                plan=db.scalar(select(Plan).where(Plan.session_id==id));self.assertEqual(plan.created_at,utc_iso(stamp))
                original=plan.created_at;confirm(id,Confirmation(confirm=True,version=1),db,self.user);self.assertEqual(plan.created_at,original)
    def test_successful_generation_records_real_utc_time_without_external_calls(self):
        tomorrow=date.today()+timedelta(days=1)
        requirements={'hotel_id':'hH','check_in':str(tomorrow),'check_out':str(tomorrow+timedelta(days=1)),'adults':2,'interests':['音乐'],'duration_minutes':60,'radius_km':5}
        evidence=[{'id':'D1','venue_id':'v1','text':'来源摘录','title':'来源','url':'https://example.org'}]
        with self.Session() as db,patch('app.ai.planner.extract_message',return_value={}),patch('app.ai.planner.get_weather',return_value=None),patch('app.ai.planner.get_selected_routes',return_value=None),patch('app.prices.query_prices',new=AsyncMock(return_value={'status':'unavailable','rooms':[]})),patch('app.ai.planner.retrieve_planner_venues',return_value={'candidates':[{'id':'v1','name':'v1','address':'上海','knowledge':evidence}],'citations':evidence,'venue_retrieval':[]}),patch('app.ai.planner.generate_plan_a_copy',return_value={'theme':'音乐文化','fit_reason':'回应音乐兴趣','stop_cards':[{'venue_id':'v1','cultural_intro':'来源摘录','recommendation_reason':'回应兴趣','learning_takeaway':'理解文化','source_ids':['D1']}]}):
            before=datetime.now(timezone.utc);result=build_graph(db).invoke({'message':'','requirements':requirements});after=datetime.now(timezone.utc)
            self.assertEqual(result['status'],'awaiting_confirmation');stamp=datetime.fromisoformat(result['created_at'])
            self.assertLessEqual(before,stamp);self.assertLessEqual(stamp,after)

class PlanMigrationTests(unittest.TestCase):
    def test_backup_idempotent_migration_keeps_old_content_and_unknown_times(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'old.sqlite3'
            with closing(sqlite3.connect(path)) as db,db:
                db.execute('CREATE TABLE plans(id TEXT PRIMARY KEY,user_id INTEGER,content TEXT)')
                db.executemany('INSERT INTO plans VALUES(?,?,?)',[(str(i),i,json.dumps({'title':'旧策划书'+str(i)})) for i in range(3)])
            engine=create_engine('sqlite:///'+str(path));backup=migrate_plan_created_at(engine,Path(tmp)/'backups')
            self.assertIsNotNone(backup);self.assertIsNone(migrate_plan_created_at(engine,Path(tmp)/'backups'))
            with closing(sqlite3.connect(path)) as db,closing(sqlite3.connect(backup)) as old:
                self.assertEqual(db.execute('SELECT id,user_id,content FROM plans ORDER BY id').fetchall(),old.execute('SELECT * FROM plans ORDER BY id').fetchall())
                self.assertEqual(db.execute('SELECT created_at FROM plans').fetchall(),[(None,)]*3)
            engine.dispose()
    def test_real_venue_catalogue_matches_active_source_identities(self):
        import csv
        from app.database import DEMO_ROOT
        from app.retirement import retired_ids
        with (DEMO_ROOT/'data/source/venues_clean.csv').open(encoding='utf-8-sig') as stream:
            expected={row['id'] for row in csv.DictReader(stream)}-retired_ids()
        with SessionLocal() as db:
            self.assertEqual(set(db.scalars(select(Venue.id))),expected)
if __name__=='__main__':unittest.main()
