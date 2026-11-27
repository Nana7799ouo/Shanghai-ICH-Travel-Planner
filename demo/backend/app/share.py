"""Same-origin, compiled-only gateway for an explicitly started remote demo.
Run separately: uvicorn app.share:app --host 127.0.0.1 --port 18781.
This module never starts a tunnel or changes the existing local services.
"""
from contextlib import asynccontextmanager
from pathlib import Path
import re
from urllib.parse import unquote
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from .database import DEMO_ROOT
from .main import app as business_app

SPA_ROUTES={'/','/login','/hotels','/venues','/guide','/planner','/plans','/profile','/quick-trip','/experiences',
            '/admin/hotels','/admin/venues','/admin/plans','/admin/users','/admin/service-assistance'}
ASSET_TYPES={'.js':'text/javascript','.css':'text/css','.png':'image/png',
             '.jpg':'image/jpeg','.jpeg':'image/jpeg','.svg':'image/svg+xml',
             '.webp':'image/webp','.ico':'image/x-icon','.woff':'font/woff',
             '.woff2':'font/woff2','.ttf':'font/ttf'}

def accepts_gzip(value):
    qualities={}
    for item in value.lower().split(','):
        fields=[field.strip() for field in item.split(';')]
        quality=1.0
        for field in fields[1:]:
            if field.startswith('q='):
                try: quality=float(field[2:])
                except ValueError: quality=0.0
        qualities[fields[0]]=quality
    return qualities.get('gzip',qualities.get('*',0))>0

def create_share_app(dist_dir=None,api_app=business_app):
    dist=Path(dist_dir) if dist_dir is not None else DEMO_ROOT/'frontend/dist'
    dist=dist.resolve()
    def validate_build():
        index=(dist/'index.html').resolve()
        if not index.is_relative_to(dist) or not index.is_file():
            raise RuntimeError('Compiled frontend missing: run npm run build in demo/frontend before starting the share gateway.')
        return index
    @asynccontextmanager
    async def lifespan(application):
        validate_build()
        # Mounted ASGI apps do not automatically receive lifespan events.
        async with api_app.router.lifespan_context(api_app):
            yield
    gateway=FastAPI(title='ENT205 Share Gateway',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
    class BusinessDispatch:
        def __init__(self,app): self.app=app
        async def __call__(self,scope,receive,send):
            if scope['type'] in ('http','websocket'):
                path=scope.get('path','')
                if any(path==prefix or path.startswith(prefix+'/') for prefix in ('/api','/map','/health')):
                    await api_app(scope,receive,send)
                    return
            await self.app(scope,receive,send)
    gateway.add_middleware(BusinessDispatch)
    @gateway.exception_handler(HTTPException)
    async def error(request,exc):
        return JSONResponse({'code':exc.status_code,'message':str(exc.detail)},status_code=exc.status_code)
    @gateway.get('/share/health')
    def share_health():
        ready=(dist/'index.html').is_file()
        return JSONResponse({'code':200 if ready else 503,'message':'success' if ready else 'Frontend build missing','data':{'service':'ent205-share-gateway','status':'ok' if ready else 'build_missing'}},status_code=200 if ready else 503)
    @gateway.get('/share-health')
    def launcher_health():
        ready=(dist/'index.html').is_file()
        return JSONResponse({'status':'ok' if ready else 'build_missing','service':'ENT205 share gateway'},status_code=200 if ready else 503)
    @gateway.api_route('/{path:path}',methods=['GET','HEAD'])
    def frontend(request:Request,path:str):
        # Reject encoded traversal, hidden files, Windows separators and alternate streams.
        decoded=unquote(path)
        parts=decoded.split('/')
        if '\\' in decoded or ':' in decoded or any(part.startswith('.') or part in ('.','..') for part in parts if part):
            raise HTTPException(404,'Not found')
        if '/'+path in SPA_ROUTES:
            try: index=validate_build()
            except RuntimeError: raise HTTPException(503,'Frontend build missing; run npm run build in demo/frontend.')
            return FileResponse(index,media_type='text/html',headers={'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'})
        if path.startswith('category-images/'):
            from .catalogue import category_image
            return category_image(path.removeprefix('category-images/'),dist/'category-images')
        if path.startswith('assets/'):
            candidate=(dist/path).resolve()
            if candidate.is_relative_to(dist/'assets') and candidate.is_file() and candidate.suffix.lower() in ASSET_TYPES:
                # Only compiled static files use compression. API/map/SSE dispatch is untouched.
                hashed=bool(re.search(r'-[A-Za-z0-9_-]{8,}\.[A-Za-z0-9]+$',candidate.name))
                headers={'X-Content-Type-Options':'nosniff','Cache-Control':'public, max-age=31536000, immutable' if hashed else 'public, max-age=0, must-revalidate'}
                if candidate.suffix.lower() in ('.js','.css','.svg','.json'):
                    headers['Vary']='Accept-Encoding'
                    compressed=candidate.with_name(candidate.name+'.gz').resolve()
                    if not request.headers.get('range') and accepts_gzip(request.headers.get('accept-encoding','')) and compressed.is_relative_to(dist/'assets') and compressed.is_file():
                        headers['Content-Encoding']='gzip'
                        return FileResponse(compressed,media_type=ASSET_TYPES[candidate.suffix.lower()],headers=headers)
                return FileResponse(candidate,media_type=ASSET_TYPES[candidate.suffix.lower()],headers=headers)
        raise HTTPException(404,'Not found')
    return gateway

app=create_share_app()
