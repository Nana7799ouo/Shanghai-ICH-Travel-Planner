import sys, tempfile, unittest, gzip
from pathlib import Path
from contextlib import asynccontextmanager
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from fastapi.testclient import TestClient
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.share import create_share_app
from app.main import app as business_app
from app.database import Base,get_db
from app.models import User
from app.auth import hash_password

class ShareTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.dist=Path(self.tmp.name)/'dist'
        (self.dist/'assets').mkdir(parents=True)
        (self.dist/'index.html').write_text('<!doctype html><title>Share test</title>',encoding='utf-8')
        (self.dist/'assets/app.js').write_text('console.log("compiled")',encoding='utf-8')
        (self.dist/'assets/app.css').write_text('body{}',encoding='utf-8')
        (self.dist/'assets/private.map').write_text('source code',encoding='utf-8')
        (Path(self.tmp.name)/'credentials.json').write_text('PRIVATE',encoding='utf-8')
        self.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
        Base.metadata.create_all(self.engine);self.Session=sessionmaker(bind=self.engine,expire_on_commit=False)
        def db():
            with self.Session() as session:yield session
        business_app.dependency_overrides[get_db]=db
        with self.Session() as db:
            db.add(User(username='shareuser',password=hash_password('share-test-password'),name='Share',phone='13800000000',role='user',status=1));db.commit()
        self.app=create_share_app(self.dist);self.client=TestClient(self.app)
    def tearDown(self):
        business_app.dependency_overrides.clear();self.engine.dispose();self.tmp.cleanup()
    def test_static_mime_deep_links_and_health(self):
        for path in ['/','/planner','/guide','/admin/users']:
            r=self.client.get(path);self.assertEqual(r.status_code,200);self.assertIn('text/html',r.headers['content-type'])
        self.assertIn('text/javascript',self.client.get('/assets/app.js').headers['content-type'])
        self.assertIn('text/css',self.client.get('/assets/app.css').headers['content-type'])
        self.assertEqual(self.client.head('/planner').content,b'')
        self.assertEqual(self.client.get('/share/health').json()['data']['service'],'ent205-share-gateway')
        self.assertEqual(self.client.get('/share-health').json(),{'status':'ok','service':'ENT205 share gateway'})
    def test_no_spa_fallback_or_private_files(self):
        for path in ['/api/unknown','/map/unknown','/health/unknown','/does-not-exist','/.env','/data/database/local-admin-credentials.json','/backend/app/main.py','/src/main.js','/credentials.json','/assets/private.map','/assets/%2e%2e/credentials.json','/assets/%252e%252e/credentials.json','/assets/a%5c..%5ccredentials.json','/assets/C:%5ccredentials.json','/docs','/openapi.json']:
            response=self.client.get(path)
            self.assertEqual(response.status_code,404,path)
            self.assertNotIn('Share test',response.text,path)
            self.assertNotIn('PRIVATE',response.text,path)
    def test_same_origin_api_auth_methods_and_map_cors(self):
        self.assertEqual(self.client.get('/api/auth/me').status_code,401)
        login=self.client.post('/api/auth/login',json={'username':'shareuser','password':'share-test-password'})
        self.assertEqual(login.status_code,200)
        headers={'Authorization':'Bearer '+login.json()['data']['token']}
        self.assertEqual(self.client.get('/api/auth/me',headers=headers).json()['data']['username'],'shareuser')
        self.assertEqual(self.client.get('/api/admin/users',headers=headers).status_code,403)
        self.assertEqual(self.client.post('/api/auth/me',headers=headers).status_code,405)
        self.assertEqual(self.client.post('/planner').status_code,405)
        r=self.client.options('/map/shanghai.geolibre.json',headers={'Origin':'https://web.geolibre.app','Access-Control-Request-Method':'GET'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers['access-control-allow-origin'],'https://web.geolibre.app')
    def test_build_validation_and_business_lifespan(self):
        calls=[]
        @asynccontextmanager
        async def fake_lifespan(app):
            calls.append('start');yield;calls.append('stop')
        with patch.object(business_app.router,'lifespan_context',fake_lifespan):
            with TestClient(self.app) as client:self.assertEqual(client.get('/share/health').status_code,200)
        self.assertEqual(calls,['start','stop'])
        (self.dist/'index.html').unlink()
        self.assertEqual(self.client.get('/planner').status_code,503)
        self.assertEqual(self.client.get('/share/health').status_code,503)
        with self.assertRaisesRegex(RuntimeError,'Compiled frontend missing'):
            with TestClient(self.app):pass
    def test_static_compression_negotiation_cache_and_ranges(self):
        payload=b'export const text="heritage";\n'*200
        asset=self.dist/'assets/app-Abcd1234.js'
        asset.write_bytes(payload)
        asset.with_name(asset.name+'.gz').write_bytes(gzip.compress(payload))
        for encoding in ['gzip','br, gzip;q=0.8','*;q=1','GZip']:
            r=self.client.get('/assets/app-Abcd1234.js',headers={'Accept-Encoding':encoding})
            self.assertEqual(r.headers.get('content-encoding'),'gzip')
            self.assertEqual(r.content,payload)
            self.assertEqual(int(r.headers['content-length']),len(gzip.compress(payload)))
            self.assertIn('immutable',r.headers['cache-control'])
            self.assertIn('Accept-Encoding',r.headers['vary'])
        for encoding in ['identity','gzip;q=0','gzip;q=0, *;q=1','gzip;q=invalid']:
            r=self.client.get('/assets/app-Abcd1234.js',headers={'Accept-Encoding':encoding})
            self.assertNotIn('content-encoding',r.headers)
            self.assertEqual(r.content,payload)
        head=self.client.head('/assets/app-Abcd1234.js',headers={'Accept-Encoding':'gzip'})
        self.assertEqual(head.content,b'')
        self.assertEqual(head.headers['content-encoding'],'gzip')
        r=self.client.get('/assets/app-Abcd1234.js',headers={'Accept-Encoding':'gzip','Range':'bytes=0-9'})
        self.assertEqual(r.status_code,206)
        self.assertNotIn('content-encoding',r.headers)
        self.assertEqual(r.content,payload[:10])
        self.assertEqual(self.client.get('/assets/app-Abcd1234.js.gz').status_code,404)
        self.assertEqual(self.client.get('/').headers['cache-control'],'no-cache')
    def test_api_stream_not_compressed_by_static_serving(self):
        stub=FastAPI()
        @stub.get('/api/test-stream')
        async def stream():
            async def events():
                yield 'data: first\n\n'
                yield 'data: second\n\n'
            return StreamingResponse(events(),media_type='text/event-stream')
        client=TestClient(create_share_app(self.dist,api_app=stub))
        r=client.get('/api/test-stream',headers={'Accept-Encoding':'gzip'})
        self.assertNotIn('content-encoding',r.headers)
        self.assertEqual(r.text,'data: first\n\ndata: second\n\n')
if __name__=='__main__':unittest.main()
