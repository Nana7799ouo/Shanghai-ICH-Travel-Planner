import csv, hashlib, json, shutil
from pathlib import Path
from .database import DEMO_ROOT, Base, engine, SessionLocal
from .models import Hotel, Venue
from .retirement import retired_ids
from .spatial import nearest_links
from sqlalchemy import delete
from .migrations import migrate_plan_created_at
from .venue_identity import current_fields,updates
EXPECTED_FILES={'hotels_clean.csv':234,'venues_clean.csv':130}
MAP_NAME='ShangHai_Browser.geolibre.json'
def prepare_sources(demo_root=None,allow_bootstrap=False,parent_root=None):
    """Normal startup reads only demo. Parent import requires an explicit opt-in."""
    demo_root=Path(demo_root) if demo_root is not None else DEMO_ROOT
    source=Path(demo_root)/'data/source'
    required=[*EXPECTED_FILES,'final_address_version.json',MAP_NAME,'source_assets.json']
    missing=[name for name in required if not (source/name).is_file()]
    if missing:
        if not allow_bootstrap: raise RuntimeError('Demo source copies missing; run explicit import: '+', '.join(missing))
        # Never overwrite an incomplete/corrupt existing source set automatically.
        existing=[name for name in required if (source/name).exists()]
        if existing: raise RuntimeError('Partial source set exists; repair explicitly instead of overwriting: '+', '.join(missing))
        parent=Path(parent_root) if parent_root else Path(demo_root).parent
        original=parent/'data/cleaned_data'
        source.mkdir(parents=True,exist_ok=True)
        for name in [*EXPECTED_FILES,'final_address_version.json']: shutil.copy2(original/name,source/name)
        shutil.copy2(parent/'geolibre'/MAP_NAME,source/MAP_NAME)
        assets={'map_file':MAP_NAME,'sha256':hashlib.sha256((source/MAP_NAME).read_bytes()).hexdigest(),'derived_from':'geolibre/'+MAP_NAME}
        (source/'source_assets.json').write_text(json.dumps(assets,ensure_ascii=False,indent=2),encoding='utf-8')
    manifest=json.loads((source/'final_address_version.json').read_text(encoding='utf-8-sig'))
    entries={entry['path']:entry for entry in manifest['files']}
    if set(entries)!=set(EXPECTED_FILES): raise RuntimeError('Unexpected final CSV manifest files')
    for name,count in EXPECTED_FILES.items():
        entry=entries[name];raw=(source/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=entry['sha256']: raise RuntimeError('Final CSV hash mismatch: '+name)
        if entry['record_count']!=count or len(list(csv.DictReader(raw.decode('utf-8-sig').splitlines())))!=count: raise RuntimeError('Final CSV count mismatch: '+name)
    assets=json.loads((source/'source_assets.json').read_text(encoding='utf-8'))
    if assets.get('map_file')!=MAP_NAME or hashlib.sha256((source/MAP_NAME).read_bytes()).hexdigest()!=assets.get('sha256'): raise RuntimeError('Demo map source hash mismatch')
    return source

def initialize_data(allow_bootstrap=False):
    source=prepare_sources(allow_bootstrap=allow_bootstrap)
    retired=retired_ids(DEMO_ROOT)
    migrate_plan_created_at(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for model,filename in [(Hotel,'hotels_clean.csv'),(Venue,'venues_clean.csv')]:
            with (source/filename).open(encoding='utf-8-sig',newline='') as f:
                for row in csv.DictReader(f):
                    if model is Venue and row['id'] in retired:continue
                    if model is Venue:row=current_fields(row,DEMO_ROOT)
                    if not db.get(model,row['id']):
                        row['longitude'],row['latitude']=float(row['longitude']),float(row['latitude'])
                        db.add(model(**row))
        for venue_id,fields in updates(DEMO_ROOT).get('overrides',{}).items():
            venue=db.get(Venue,venue_id)
            if venue:
                for key,value in fields.items():setattr(venue,key,value)
        if retired:db.execute(delete(Venue).where(Venue.id.in_(retired)))
        db.commit()
    generate_map(source)

def generate_map(source):
    project=json.loads((Path(source)/MAP_NAME).read_text(encoding='utf-8'))
    layers=project['layers']
    hotels=next(x for x in layers if x['name'].startswith('酒店原始点'))
    venues=next(x for x in layers if x['name'].startswith('场馆原始点'))
    links=next(x for x in layers if '连线' in x['name'])
    if [len(x['geojson']['features']) for x in [hotels,venues,links]]!=[234,130,287]: raise RuntimeError('Map source layer counts mismatch')
    retired=retired_ids(DEMO_ROOT)
    for feature in venues['geojson']['features']:
        feature['properties']=current_fields(feature['properties'],DEMO_ROOT)
        feature['geometry']['coordinates']=[float(feature['properties']['longitude']),float(feature['properties']['latitude'])]
    if retired:
        venues['geojson']['features']=[feature for feature in venues['geojson']['features'] if feature['properties']['id'] not in retired]
        links['geojson']['features']=nearest_links(hotels['geojson']['features'],venues['geojson']['features'])
    venues['name']=f"场馆原始点（{len(venues['geojson']['features'])}）"
    links['name']=f"酒店与场馆最近邻连线（{len(links['geojson']['features'])}）"
    for layer in (hotels,venues,links):
        layer.setdefault('metadata',{})['featureCount']=len(layer['geojson']['features'])
    project['layers']=[hotels,venues,links]
    for layer in project['layers']: layer['visible']=True
    project['selectedLayerId']=venues['id']
    target=DEMO_ROOT/'data/map/shanghai.geolibre.json'
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(project,ensure_ascii=False),encoding='utf-8')
