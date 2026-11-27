"""Read-only catalogue metadata; never infers venue categories from a name."""
import json
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .database import DEMO_ROOT,get_db
from .models import Hotel,Venue
from .auth import get_current_user

CATEGORY_NAMES={
    'literature':'民间文学','music':'传统音乐','dance':'传统舞蹈','opera':'传统戏剧',
    'quyi':'曲艺','sports':'传统体育、游艺与杂技','fine_arts':'传统美术',
    'crafts':'传统技艺','medicine':'传统医药','customs':'民俗',
}
DISTRICTS=('黄浦区','徐汇区','长宁区','静安区','普陀区','虹口区','杨浦区','闵行区',
           '宝山区','嘉定区','浦东新区','金山区','松江区','青浦区','奉贤区','崇明区')
CLASSIFICATION_PATH=DEMO_ROOT/'data/venue_classification.json'
IMAGE_METADATA_PATH=DEMO_ROOT/'data/category_images.json'
class CatalogueUnavailable(ValueError):
    pass

def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError,ValueError,TypeError) as exc:
        raise CatalogueUnavailable('分类目录数据缺失或损坏，完整场馆列表仍可查看') from exc

def validate_category(category):
    ids=category.split(',') if category else []
    if any(id not in CATEGORY_NAMES for id in ids):
        raise HTTPException(422,'未知非遗类别')
    return set(ids)
from fastapi.responses import FileResponse
IMAGE_TYPES={'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.svg':'image/svg+xml'}
def category_image(filename,base_dir=None):
    base=(Path(base_dir) if base_dir is not None else DEMO_ROOT/'frontend/public/category-images').resolve()
    if not filename or any(x in filename for x in ('/','\\',':')) or filename.startswith('.'):
        raise HTTPException(404,'图片不存在')
    target=(base/filename).resolve()
    if not target.is_relative_to(base) or not target.is_file() or target.suffix.lower() not in IMAGE_TYPES:
        raise HTTPException(404,'图片不存在')
    return FileResponse(target,media_type=IMAGE_TYPES[target.suffix.lower()],headers={'X-Content-Type-Options':'nosniff'})

def load_classification(path=None):
    payload=_json(path or CLASSIFICATION_PATH)
    try:
        taxonomy=payload['categories'];records=payload['venues']
        if not isinstance(taxonomy,list) or not isinstance(records,list): raise ValueError('arrays required')
        categories={item['id']:item for item in taxonomy}
        if len(taxonomy)!=10 or set(categories)!=set(CATEGORY_NAMES): raise ValueError('invalid taxonomy')
        if any(not isinstance(item.get('name'),str) or not item['name'].strip() or not isinstance(item.get('order'),int) for item in taxonomy): raise ValueError('invalid taxonomy fields')
        if len({item['order'] for item in taxonomy})!=10: raise ValueError('duplicate taxonomy order')
        venues={}
        for item in records:
            venue_id=item['venue_id'];ids=item['category_ids'];status=item['status']
            if not isinstance(venue_id,str) or not venue_id or venue_id in venues: raise ValueError('invalid or duplicate venue id')
            if not isinstance(ids,list) or any(not isinstance(id,str) or id not in categories for id in ids): raise ValueError('unknown category id')
            if len(ids)!=len(set(ids)) or status not in ('verified','provisional','unresolved'): raise ValueError('invalid membership or status')
            if status=='unresolved' and ids: raise ValueError('unresolved category cannot have membership')
            venues[venue_id]={'category_ids':ids,'status':status}
        return {'categories':sorted(categories.values(),key=lambda item:item['order']),'venues':venues}
    except (KeyError,TypeError,ValueError) as exc:
        raise CatalogueUnavailable('分类目录格式无效，完整场馆列表仍可查看') from exc

def optional_classification():
    try: return load_classification()
    except CatalogueUnavailable: return None

def venue_classification(venue_id,snapshot):
    if snapshot is None: return {'categories':[],'classification_status':'unavailable'}
    record=snapshot['venues'].get(venue_id)
    if record is None: return {'categories':[],'classification_status':'unclassified'}
    ids=set(record['category_ids'])
    return {'categories':[{'id':item['id'],'name':item['name']} for item in snapshot['categories'] if item['id'] in ids],'classification_status':record['status']}

def category_venue_ids(category,snapshot):
    categories=validate_category(category)
    if snapshot is None: raise HTTPException(503,'分类目录数据不可用，请先查看全部场馆')
    return {venue_id for venue_id,item in snapshot['venues'].items() if categories.intersection(item['category_ids'])}

def load_images(path=None):
    payload=_json(path or IMAGE_METADATA_PATH)
    try:
        rows=payload['categories'];images={item['id']:item for item in rows}
        if payload.get('schema_version')!=1 or len(rows)!=10 or set(images)!=set(CATEGORY_NAMES): raise ValueError('invalid images')
        for item in rows:
            url=item['image_url']
            if not isinstance(url,str) or not url.startswith('/category-images/'): raise ValueError('invalid image url')
            filename=url.removeprefix('/category-images/')
            if not filename or any(x in filename for x in ('/','\\',':','?','#')) or filename.startswith('.') or Path(filename).suffix.lower() not in IMAGE_TYPES: raise ValueError('unsafe image path')
            for field in ('image_alt','image_credit','image_source_url'):
                if not isinstance(item.get(field),str): raise ValueError('invalid image metadata')
        return images
    except (KeyError,ValueError,TypeError) as exc:
        raise CatalogueUnavailable('类别图片元数据格式无效') from exc

router=APIRouter()
@router.get('/api/catalogue/filters')
def filters(user=Depends(get_current_user),db:Session=Depends(get_db)):
    try:
        snapshot=load_classification();images=load_images()
    except CatalogueUnavailable as exc: raise HTTPException(503,str(exc))
    hotel_counts=dict(db.execute(select(Hotel.district,func.count()).where(Hotel.status==1).group_by(Hotel.district)).all())
    active_ids=set(db.scalars(select(Venue.id).where(Venue.status==1)))
    counts={category_id:len(active_ids & category_venue_ids(category_id,snapshot)) for category_id in CATEGORY_NAMES}
    classified={venue_id for venue_id,item in snapshot['venues'].items() if item['category_ids']}
    return {'code':200,'message':'success','data':{
        'districts':[{'id':name,'name':name,'count':hotel_counts.get(name,0)} for name in DISTRICTS],
        'categories':[{'id':item['id'],'name':item['name'],'order':item['order'],**{field:images[item['id']][field] for field in ('image_url','image_alt','image_credit','image_source_url')},'count':counts[item['id']]} for item in snapshot['categories']],
        'unclassified_count':len(active_ids-classified),
    }}
@router.get('/category-images/{filename}')
def public_category_image(filename:str):
    return category_image(filename)
