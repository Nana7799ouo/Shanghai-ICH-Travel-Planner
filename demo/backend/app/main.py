from typing import Literal
from .ai.bilingual import alias_ids
from contextlib import asynccontextmanager
from urllib.parse import quote
from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, func, or_, delete, case
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .database import get_db, DEMO_ROOT
from .models import User, Hotel, Venue, AuthToken
from .auth import get_current_user, require_admin, hash_password, verify_password, issue_token
from .analytics import Analytics, router as analytics_router
from .schemas import Register, Login, Profile, Password, ResourceInput, ResourcePatch, PriceRequest
from .import_data import initialize_data
from .retirement import retired_ids
from .prices import query_prices
from .catalogue import router as catalogue_router, optional_classification, venue_classification, validate_category, category_venue_ids, DISTRICTS

def ok(data=None): return {'code':200,'message':'success','data':data}
def serialize(row,classification=None,language='zh'):
    result={c.name:getattr(row,c.name) for c in row.__table__.columns if c.name not in ('password','token_hash')}
    if isinstance(row,Venue):
        result.update(venue_classification(row.id,classification if classification is not None else optional_classification()))
        from .venue_operations import public_information
        result['visitor_information']=public_information(row.id,language)
    return result
@asynccontextmanager
async def lifespan(app):
    initialize_data()
    yield
app=FastAPI(title='ENT205 Shanghai ICH Demo',lifespan=lifespan)
app.include_router(catalogue_router)
app.include_router(analytics_router)
class ScopedCORSMiddleware:
    def __init__(self, app):
        self.business = CORSMiddleware(app,allow_origins=['http://127.0.0.1:5174','http://localhost:5174'],allow_methods=['*'],allow_headers=['Authorization','Content-Type'])
        self.map = CORSMiddleware(app,allow_origins=['https://web.geolibre.app'],allow_methods=['GET','OPTIONS'],allow_headers=['*'])
    async def __call__(self,scope,receive,send):
        if scope.get('path') == '/map/shanghai.geolibre.json':
            async def map_send(message):
                if message['type']=='http.response.start':
                    message.setdefault('headers',[]).append((b'access-control-allow-private-network',b'true'))
                await send(message)
            await self.map(scope,receive,map_send)
        else: await self.business(scope,receive,send)
app.add_middleware(ScopedCORSMiddleware)

@app.exception_handler(HTTPException)
async def http_error(request,exc): return JSONResponse(status_code=exc.status_code,content={'code':exc.status_code,'message':str(exc.detail)})
@app.exception_handler(RequestValidationError)
async def validation_error(request,exc): return JSONResponse(status_code=422,content={'code':422,'message':'请求字段无效','errors':[{'field':'.'.join(map(str,e['loc'])),'message':e['msg']} for e in exc.errors()]})
@app.get('/health')
def health(): return ok({'status':'ok'})
@app.post('/api/auth/register')
def register(body:Register,db:Session=Depends(get_db),analytics:Analytics=None):
    user=User(**body.model_dump(exclude={'password'}),password=hash_password(body.password),role='user',status=1)
    db.add(user)
    try: db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'账号已存在')
    if analytics: analytics.record('register_succeeded','login',user=user)
    return ok(serialize(user))
@app.post('/api/auth/login')
def login(body:Login,db:Session=Depends(get_db),analytics:Analytics=None):
    user=db.scalar(select(User).where(User.username==body.username))
    if not user or not verify_password(body.password,user.password) or user.status != 1:
        raise HTTPException(401,'账号或密码错误')
    token=issue_token(db,user)
    if analytics: analytics.record('login_succeeded','login',user=user)
    return ok({'token':token,'user':serialize(user)})
@app.get('/api/auth/me')
def me(user=Depends(get_current_user)): return ok(serialize(user))
@app.patch('/api/auth/me')
def profile(body:Profile,user=Depends(get_current_user),db:Session=Depends(get_db)):
    updates=body.model_dump(exclude_unset=True)
    if any(updates.get(k,'valid') is None for k in ('name','phone')): raise HTTPException(422,'名称与手机号不能为空')
    for key,value in updates.items(): setattr(user,key,value)
    db.commit(); return ok(serialize(user))
@app.post('/api/auth/password')
def password(body:Password,user=Depends(get_current_user),db:Session=Depends(get_db)):
    if not verify_password(body.old_password,user.password): raise HTTPException(400,'原密码错误')
    user.password=hash_password(body.new_password)
    db.execute(delete(AuthToken).where(AuthToken.user_id==user.id)); db.commit()
    return ok({'reauthenticate':True})
@app.get('/api/admin/users')
def users(page:int=Query(1,ge=1),page_size:int=Query(12,ge=1,le=100),admin=Depends(require_admin),db:Session=Depends(get_db)):
    return ok({'list':[serialize(x) for x in db.scalars(select(User).offset((page-1)*page_size).limit(page_size))],'total':db.scalar(select(func.count()).select_from(User)),'page':page,'page_size':page_size})
def resource_routes(kind,model):
    def listing(language:Literal['zh','en']='zh',keywords:str='',district:str='',category:str='',page:int=Query(1,ge=1),page_size:int=Query(12,ge=1,le=100),user=Depends(get_current_user),db:Session=Depends(get_db)):
        snapshot=optional_classification() if model is Venue else None
        if category:
            validate_category(category)
            if model is not Venue: raise HTTPException(422,'酒店列表不支持非遗类别筛选')
        stmt=select(model).where(model.status==1)
        if category: stmt=stmt.where(model.id.in_(category_venue_ids(category,snapshot)))
        if keywords: stmt=stmt.where(or_(model.name.contains(keywords),model.address.contains(keywords),model.id.in_(alias_ids('venue' if model is Venue else 'hotel',keywords))))
        if district: stmt=stmt.where(model.district==district)
        total=db.scalar(select(func.count()).select_from(stmt.subquery()))
        return ok({'list':[serialize(x,snapshot,language) for x in db.scalars(stmt.order_by(model.id).offset((page-1)*page_size).limit(page_size))],'total':total,'page':page,'page_size':page_size})
    def admin_listing(language:Literal['zh','en']='zh',keywords:str='',district:str='',category:str='',page:int=Query(1,ge=1),page_size:int=Query(12,ge=1,le=100),admin=Depends(require_admin),db:Session=Depends(get_db)):
        snapshot=optional_classification() if model is Venue else None
        if category:
            validate_category(category)
            if model is not Venue:raise HTTPException(422,'酒店列表不支持非遗类别筛选')
        stmt=select(model)
        if category:stmt=stmt.where(model.id.in_(category_venue_ids(category,snapshot)))
        if keywords: stmt=stmt.where(or_(model.name.contains(keywords),model.address.contains(keywords),model.id.in_(alias_ids('venue' if model is Venue else 'hotel',keywords))))
        if district: stmt=stmt.where(model.district==district)
        return ok({'list':[serialize(x,snapshot,language) for x in db.scalars(stmt.order_by(case({name:rank for rank,name in enumerate(DISTRICTS)},value=model.district,else_=len(DISTRICTS)),model.name,model.id).offset((page-1)*page_size).limit(page_size))],'total':db.scalar(select(func.count()).select_from(stmt.subquery())),'page':page,'page_size':page_size})
    def detail(id:str,user=Depends(get_current_user),db:Session=Depends(get_db)):
        row=db.get(model,id)
        if not row or row.status!=1: raise HTTPException(404,'资源不存在')
        return ok(serialize(row))
    def create(body:ResourceInput,admin=Depends(require_admin),db:Session=Depends(get_db)):
        if model is Venue and body.id in retired_ids():raise HTTPException(409,'该场馆已退役，不能重新创建')
        if db.get(model,body.id): raise HTTPException(409,'资源ID已存在')
        row=model(**body.model_dump()); db.add(row); db.commit(); return ok(serialize(row))
    def update(id:str,body:ResourcePatch,admin=Depends(require_admin),db:Session=Depends(get_db)):
        row=db.get(model,id)
        if not row: raise HTTPException(404,'资源不存在')
        for key,value in body.model_dump(exclude_unset=True).items():
            if value is None: raise HTTPException(422,'资源字段不能为空')
            setattr(row,key,value)
        db.commit(); return ok(serialize(row))
    def remove(id:str,admin=Depends(require_admin),db:Session=Depends(get_db)):
        row=db.get(model,id)
        if not row: raise HTTPException(404,'资源不存在')
        row.status=0; db.commit(); return ok({'id':id,'status':0})
    app.add_api_route('/api/'+kind,listing,methods=['GET'])
    app.add_api_route('/api/'+kind+'/{id}',detail,methods=['GET'])
    app.add_api_route('/api/admin/'+kind,admin_listing,methods=['GET'])
    app.add_api_route('/api/admin/'+kind,create,methods=['POST'])
    app.add_api_route('/api/admin/'+kind+'/{id}',update,methods=['PATCH'])
    app.add_api_route('/api/admin/'+kind+'/{id}',remove,methods=['DELETE'])
resource_routes('hotels',Hotel)
resource_routes('venues',Venue)
@app.post('/api/hotels/{id}/prices')
async def prices(id:str,body:PriceRequest,user=Depends(get_current_user),db:Session=Depends(get_db)):
    hotel=db.get(Hotel,id)
    if not hotel or hotel.status!=1: raise HTTPException(404,'酒店不存在')
    return ok(await query_prices(hotel,body.check_in,body.check_out,body.adults))
@app.get('/api/map/config')
def map_config(user=Depends(get_current_user)):
    import json
    project=json.loads((DEMO_ROOT/'data/map/shanghai.geolibre.json').read_text(encoding='utf-8'))
    counts=dict(zip(('hotels','venues','links'),[len(layer['geojson']['features']) for layer in project['layers']]))
    url='http://127.0.0.1:18780/map/shanghai.geolibre.json'
    return ok({'project_url':url,'embed_url':'https://web.geolibre.app/?url='+quote(url,safe='')+'&layout=viewer','layers':['酒店原始点','场馆原始点','酒店与场馆最近邻连线'],'counts':counts})
@app.api_route('/map/shanghai.geolibre.json',methods=['GET','OPTIONS'])
def map_project(request:Request):
    headers={'Access-Control-Allow-Origin':'https://web.geolibre.app','Access-Control-Allow-Methods':'GET, OPTIONS','Access-Control-Allow-Headers':'*','Access-Control-Allow-Private-Network':'true'}
    if request.method=='OPTIONS': return JSONResponse({},headers=headers)
    return FileResponse(DEMO_ROOT/'data/map/shanghai.geolibre.json',media_type='application/json',headers=headers)
try:
    from .ai.router import router as ai_router
    app.include_router(ai_router)
except ModuleNotFoundError as exc:
    if exc.name not in ('app.ai','app.ai.router'): raise

from .schemas import UserPatch
@app.patch('/api/admin/users/{id}')
def edit_user(id:int,body:UserPatch,admin=Depends(require_admin),db:Session=Depends(get_db)):
    row=db.get(User,id)
    if not row: raise HTTPException(404,'用户不存在')
    updates=body.model_dump(exclude_unset=True)
    if any(value is None for value in updates.values()): raise HTTPException(422,'角色与状态不能为空')
    if row.id==admin.id and (updates.get('role','admin')!='admin' or updates.get('status',1)!=1): raise HTTPException(400,'不能停用或降级当前管理员')
    for key,value in updates.items(): setattr(row,key,value)
    db.execute(delete(AuthToken).where(AuthToken.user_id==row.id));db.commit()
    return ok(serialize(row))
