"""On-demand public WeHotel room quotes using its ordinary browser protocol.
No user cookies or login credentials are read; CAPTCHA/login barriers are returned.
"""
from datetime import datetime, timezone, date
from urllib.parse import urlencode
from pathlib import Path
import json,hashlib,math,asyncio
from .room_combinations import attach_combinations
import httpx
from fastapi import HTTPException
from .database import DEMO_ROOT
BASE='https://hotel.bestwehotel.com'
def localized(value):
    return str(value.get('0') or value.get('1') or '') if isinstance(value,dict) else str(value or '')
def parse_rooms(payload,hotel_id,adults,url,nights,quoted_occupancy=None):
    rooms=[]
    if payload.get('success') is not True or not isinstance(payload.get('data'),list): return rooms
    for room in payload['data']:
        if room.get('innId')!=hotel_id: continue
        try: capacity=int(room.get('maxCheckIn') or 0) or None
        except (TypeError,ValueError): capacity=None
        if capacity is not None and capacity<1:capacity=None
        # Official room template displays (rate.maxAmount || room.maxCheckIn) beside the guest icon.
        # bookingType=2 is explicitly disabled, so stale prices on sold-out rooms are excluded.
        for rate in room.get('rate') or []:
            price=rate.get('sellingRate')
            if isinstance(price,bool) or not isinstance(price,(int,float)) or not math.isfinite(price) or price<=0: continue
            if str(rate.get('bookingType','0')) not in ('0','1') or rate.get('blockCodeStatus') == 0: continue
            try: rate_capacity=int(rate.get('maxAmount') or 0) or None
            except (TypeError,ValueError): rate_capacity=None
            caps=[cap for cap in (capacity,rate_capacity) if cap is not None and cap>0]
            effective_capacity=min(caps) if caps else None
            if quoted_occupancy is not None and (effective_capacity is None or effective_capacity<quoted_occupancy):continue
            inventory=[]
            for record in (room,rate):
                for key in ('remainingRooms','availableRooms'):
                    value=record.get(key)
                    if isinstance(value,int) and not isinstance(value,bool) and value>=0:inventory.append(value)
            inventory_limit=min(inventory) if inventory else None
            if inventory_limit==0:continue
            if rate.get('needDoc') or rate.get('mustSelf')=='1' or rate.get('cantBookingDate'): continue
            rules=rate.get('liveRule') or {}
            if not str(rules.get('arriveDateTimeStr','')).startswith(str(payload.get('_check_in',''))): continue
            if payload.get('_check_out') and not str(rules.get('leaveDateTimeStr','')).startswith(payload['_check_out']): continue
            rooms.append({'name':localized(room.get('roomTypeName'))+' / '+localized(rate.get('roomRateName')),'price':price,'currency':'CNY','price_scope':('每间一晚参考价；税费与结算价以官网为准' if nights==1 else '官网展示价；多晚均价或总价口径待确认，请以官网结算为准'),'conditions':{'room_type_code':room.get('roomTypeCode'),'rate_code':rate.get('roomRateCode'),'requested_adults':adults,'maximum_guests':effective_capacity,'room_capacity':capacity,'rate_capacity':rate_capacity,'quoted_occupancy':quoted_occupancy,'source_link_adults_per_room':quoted_occupancy or 1,'inventory_limit':inventory_limit,'occupancy_note':('按每间实际入住人数查询。' if quoted_occupancy else '公共展示价，来源链接为一间一人参考条件，组合按公开容量计算。')+'实际房间分配、库存、成人入住及早餐政策需官网确认','breakfast_count':rate.get('breakfastCount'),'cancellation':(rate.get('cancelInfo') or {}).get('cancelContent'),'tax_state':rate.get('taxState'),'service_charge_state':rate.get('chargeState'),'payment_required':rate.get('mustPay'),'nights':nights,'live_rule':rules},'source_url':url})
    return rooms
async def query_prices(hotel,check_in,check_out,adults=2):
    if isinstance(check_in,str): check_in=date.fromisoformat(check_in)
    if isinstance(check_out,str): check_out=date.fromisoformat(check_out)
    nights=(check_out-check_in).days
    if check_in<date.today() or nights<=0 or nights>30 or not 1<=adults<=8: raise HTTPException(422,'入住日期需不早于今天，离店晚于入住，最多30晚；成人1至8位')
    url=BASE+'/HotelDetail?'+urlencode({'hotelId':hotel.id,'checkInDate':str(check_in),'checkOutDate':str(check_out),'extend':f'1,{adults},0,0,0,0'})
    result={'status':'unavailable','checked_at':datetime.now(timezone.utc).isoformat(),'check_in':str(check_in),'check_out':str(check_out),'adults':adults,'hotel_id':hotel.id,'rooms':[],'room_options':[],'combinations':[],'sources':[{'title':'WeHotel 官方酒店房型实时查询','url':url},{'title':'WeHotel 房型报价接口','url':BASE+'/api/hotel/queryRoomRateList'}],'message':'指定条件下未取得可验证的房型报价。'}
    # Only imported provider IDs are queried; administrator-created IDs are not guessed.
    import csv
    with (DEMO_ROOT/'data/source/hotels_clean.csv').open(encoding='utf-8-sig') as f:
        imported={row['id']:row['name'] for row in csv.DictReader(f)}
    if hotel.id not in imported:
        result['message']='此酒店没有已验证的官方来源ID，不能查询报价。';return result
    try:
        async with asyncio.timeout(35), httpx.AsyncClient(timeout=25,follow_redirects=False,headers={'User-Agent':'Mozilla/5.0 ENT205-local-demo','Referer':url}) as client:
            response=await client.post(BASE+'/api/hotel/queryHotelDetail',json={'hotelId':hotel.id,'langType':'0','mapType':'1','channelCode':'CA00046'})
            detail=response.json()
            info=(detail.get('data') or {}).get('hotel') or {}
            if detail.get('success') is not True or info.get('innId')!=hotel.id:
                result['message']='官方酒店ID未验证，未查询报价。';return result
            official_name=localized(info.get('innName'))
            if official_name and official_name!=imported[hotel.id]:
                result['message']='官方酒店名称与最终数据不一致，需人工核实后查询。';return result
            server=(await client.get(BASE+'/api/serverTime')).json()
            if server.get('code')!=0: raise ValueError('server time unavailable')
            t=server['data']
            # Configuration is public browser source, never a user API credential.
            protocol=json.loads((DEMO_ROOT/'data/source/public_client_protocol.json').read_text(encoding='utf-8'))
            keys=protocol['keys'];cfg=protocol['config']['BLUE'];app=cfg[keys['app']]
            headers={keys['appHeader']:app,keys['signatureHeader']:hashlib.md5(f"{app}_{t}_{cfg[keys['seed']]}".encode()).hexdigest(),keys['timeHeader']:str(t),keys['extraHeader']:'CLI0012'}
            body={'channelCode':'CA00046','langType':'0','innId':hotel.id,'beginDate':str(check_in),'endDate':str(check_out),'days':nights,'brandId':info.get('brandCode')}
            multi_price=bool((detail.get('data') or {}).get('multiPrice'))
            slots=asyncio.Semaphore(3)
            async def fetch(occupancy):
                async with slots:
                    request=dict(body)
                    if occupancy is not None:request.update(rooms=1,adultAndChildParam={'adults':occupancy,'children':0,'childrenAge':[]})
                    response=await client.post(BASE+'/api/hotel/queryRoomRateList',json=request,headers=headers)
                    if response.status_code in (401,403,429) or any(x in response.text.lower() for x in ('captcha','验证码','安全验证')):return [],'blocked'
                    payload=response.json()
                    if payload.get('msgCode') in (401,403) or payload.get('code') in (405,411,1110,1107):return [],'blocked'
                    payload['_check_in']=str(check_in);payload['_check_out']=str(check_out)
                    per_room_url=BASE+'/HotelDetail?'+urlencode({'hotelId':hotel.id,'checkInDate':str(check_in),'checkOutDate':str(check_out),'extend':f'1,{occupancy or 1},0,0,0,0'})
                    parsed=parse_rooms(payload,hotel.id,adults,per_room_url,nights,quoted_occupancy=occupancy)
                    rates=[rate for room in (payload.get('data') or []) if room.get('innId')==hotel.id for rate in (room.get('rate') or [])] if payload.get('success') is True and isinstance(payload.get('data'),list) else []
                    return parsed,('no_bookable_rates' if rates and all(str(rate.get('bookingType'))=='2' for rate in rates) else 'ok')
            occupancies=list(range(1,adults+1)) if multi_price else [None]
            async def safe_fetch(occupancy):
                try:return await fetch(occupancy)
                except (httpx.HTTPError,ValueError,KeyError,TypeError):return [],'error'
            tasks=[asyncio.create_task(safe_fetch(n)) for n in occupancies]
            done,pending=await asyncio.wait(tasks,timeout=22)
            for task in pending:task.cancel()
            if pending:await asyncio.gather(*pending,return_exceptions=True)
            responses=[task.result() for task in tasks if task in done]
            failed=sum(status not in ('ok','no_bookable_rates') for rooms,status in responses)
            result['occupancy_queries']={'requested':occupancies,'completed':len(done),'timed_out':len(pending),'failed':failed,'partial':bool(pending or failed),'max_concurrency':3}
            result['rooms']=[room for rooms,status in responses for room in rooms]
            if not result['rooms'] and any(status=='blocked' for rooms,status in responses):result.update(status='blocked',message='官方页面要求验证或限制访问，请打开来源核实。')
            elif not result['rooms'] and (pending or any(status=='error' for rooms,status in responses)):result.update(status='error',message='部分入住人数报价未取得，可重试或打开官网核对。')
            if not result['rooms'] and not pending and responses and all(status=='no_bookable_rates' for rooms,status in responses):
                result.update(reason_code='no_bookable_rates',message='所选日期官网房型均标记为不可预订，暂无可预订报价；不是接口故障，请调整日期或打开官网核实。')
            attach_combinations(result)
            if result['rooms']:
                result.update(status='available',message='已查询官方实时房型展示价；仅供策划参考，库存、入住规则及结算价以官网为准。',verified_property_name=official_name or imported[hotel.id])
                if result['occupancy_queries']['partial']:result['message']+='部分入住人数报价未取得或受访问限制，当前报价及组合不完整，可重试或打开官网核对。'
    except (httpx.HTTPError,ValueError,KeyError,TypeError,TimeoutError):
        result.update(status='error',message='官方报价服务暂不可用或返回格式已变化，未展示报价。')
    return result
