"""Deterministic occupancy allocations. These are quote references, not reservations."""
from decimal import Decimal
from hashlib import sha256
import json,math
MAX_COMBINATIONS=24
MAX_STATES=160

def room_options(rooms):
    options=[];seen=set()
    for room in rooms:
        c=room.get('conditions') or {};amount=room.get('price')
        if isinstance(amount,bool) or not isinstance(amount,(int,float)) or not math.isfinite(amount) or amount<=0:continue
        currency=room.get('currency');url=room.get('source_url')
        if not currency or not isinstance(url,str) or not url.startswith(('https://','http://')):continue
        cap=c.get('maximum_guests');cap=cap if isinstance(cap,int) and not isinstance(cap,bool) and 1<=cap<=99 else None
        occupancy=c.get('quoted_occupancy');occupancy=occupancy if isinstance(occupancy,int) and not isinstance(occupancy,bool) else None
        unit='room_night' if room.get('price_scope')=='每间一晚参考价；税费与结算价以官网为准' else 'display_unit_unknown'
        raw=dict(room_type_code=c.get('room_type_code'),rate_code=c.get('rate_code'),name=room.get('name'),capacity=cap,quoted_occupancy=occupancy,price=amount,currency=currency,quote_unit=unit,price_scope=room.get('price_scope'),conditions=c,source_url=url,inventory_status='unverified',inventory_limit=c.get('inventory_limit'))
        identity=json.dumps(raw,ensure_ascii=False,sort_keys=True)
        raw['quote_id']='RQ-'+sha256(identity.encode()).hexdigest()[:16]
        if raw['quote_id'] not in seen:options.append(raw);seen.add(raw['quote_id'])
    return options

def build_combinations(options,adults):
    if not isinstance(adults,int) or isinstance(adults,bool) or not 1<=adults<=8:return []
    # Keep computation bounded without hiding the complete original options list.
    usable=[o for o in options if o.get('capacity') and o.get('room_type_code') and o.get('inventory_limit')!=0]
    ranked=sorted(usable,key=lambda o:(Decimal(str(o['price'])),o['quote_id']))
    occupancy_groups={}
    for option in ranked:occupancy_groups.setdefault(option.get('quoted_occupancy'),[]).append(option)
    usable=[]
    for index in range(max((len(rows) for rows in occupancy_groups.values()),default=0)):
        usable.extend(rows[index] for rows in occupancy_groups.values() if index<len(rows))
        if len(usable)>=128:break
    usable=usable[:128]
    by_id={o['quote_id']:o for o in usable}
    states={0:[()]}
    def price(state):return sum((Decimal(str(by_id[q]['price'])) for q,n in state),Decimal(0))
    def valid_inventory(state):
        counts={};limits={}
        for q,n in state:
            o=by_id[q];key=o['room_type_code'];counts[key]=counts.get(key,0)+1
            limit=o.get('inventory_limit')
            if isinstance(limit,int) and not isinstance(limit,bool) and limit>=0:limits[key]=min(limits.get(key,limit),limit)
        return all(count<=limits.get(key,99) for key,count in counts.items())
    for covered in range(adults):
        for state in states.get(covered,[]):
            for o in usable:
                if state and (o['currency'],o['quote_unit'])!=(by_id[state[0][0]]['currency'],by_id[state[0][0]]['quote_unit']):continue
                occupancy=o.get('quoted_occupancy')
                choices=[occupancy] if occupancy else range(1,min(o['capacity'],adults-covered)+1)
                for n in choices:
                    if not isinstance(n,int) or n<1 or n>o['capacity'] or covered+n>adults:continue
                    candidate=tuple(sorted((*state,(o['quote_id'],n))))
                    if not valid_inventory(candidate):continue
                    bucket=states.setdefault(covered+n,[])
                    if candidate not in bucket:bucket.append(candidate)
                    if len(bucket)>MAX_STATES*2:bucket[:]=sorted(bucket,key=lambda s:(len(s),price(s),s))[:MAX_STATES]
        for total in range(covered+1,adults+1):
            if total in states:states[total]=sorted(set(states[total]),key=lambda s:(len(s),price(s),s))[:MAX_STATES]
    completed=states.get(adults,[]);groups={};result=[]
    for state in completed:
        shape=tuple(sorted((by_id[q]['room_type_code'],n) for q,n in state))
        groups.setdefault(shape,[]).append(state)
    # First pass offers distinct room/occupancy configurations, then rate alternatives.
    ordered=[rows[0] for rows in groups.values()]+[s for rows in groups.values() for s in rows[1:]]
    for state in ordered[:MAX_COMBINATIONS]:
        first=by_id[state[0][0]];total=float(price(state).quantize(Decimal('.01')))
        allocations=[dict(room_index=i,quote_id=q,room_type_code=by_id[q]['room_type_code'],room_name=by_id[q]['name'],adults=n,capacity=by_id[q]['capacity'],quantity=1,unit_display_price=by_id[q]['price'],currency=by_id[q]['currency'],quote_unit=by_id[q]['quote_unit'],source_url=by_id[q]['source_url'],conditions=by_id[q]['conditions']) for i,(q,n) in enumerate(state,1)]
        result.append(dict(id='RC-'+sha256(repr(state).encode()).hexdigest()[:16],room_count=len(state),adults=adults,allocations=allocations,display_price_sum=total,currency=first['currency'],quote_unit=first['quote_unit'],pricing_basis='reference_quoted_unit_sum',stay_total=total if first['quote_unit']=='room_night' else None,inventory_status='unverified',selected=False,assumptions=['组合仅供参考；未核实同时库存，不表示已订房。','合计按各房展示计价单位相加；税费、取消及最终入住结算以官网为准。']))
    return result

def attach_combinations(result):
    result['room_options']=room_options(result.get('rooms',[]))
    result['combinations']=build_combinations(result['room_options'],result['adults'])
    result['combination_limit']=MAX_COMBINATIONS
    return result


def validate_price_combinations(price,requirements):
    """Validate stored arithmetic/ownership without re-querying or selecting rooms."""
    if 'combinations' not in price:return
    from datetime import date
    for key in ('hotel_id','adults','check_in','check_out'):
        if price.get(key)!=requirements[key]:raise ValueError('Hotel quote request identity mismatch')
    options=price.get('room_options')
    combos=price['combinations']
    if not isinstance(options,list) or not isinstance(combos,list):raise ValueError('Invalid quote collections')
    by_id={o.get('quote_id'):o for o in options if isinstance(o,dict)}
    if len(by_id)!=len(options) or None in by_id:raise ValueError('Invalid quote identities')
    nights=(date.fromisoformat(requirements['check_out'])-date.fromisoformat(requirements['check_in'])).days
    ids=set()
    for combo in combos:
        if not isinstance(combo,dict) or not isinstance(combo.get('id'),str) or combo['id'] in ids:raise ValueError('Invalid combination identity')
        ids.add(combo['id']);allocations=combo.get('allocations')
        if not isinstance(allocations,list) or not allocations or combo.get('room_count')!=len(allocations):raise ValueError('Invalid room count')
        people=0;total=Decimal(0);counts={};limits={}
        for allocation in allocations:
            option=by_id.get(allocation.get('quote_id'))
            if option is None:raise ValueError('Unknown room quote reference')
            guests=allocation.get('adults');cap=option.get('capacity')
            if isinstance(guests,bool) or not isinstance(guests,int) or isinstance(cap,bool) or not isinstance(cap,int) or not 1<=guests<=cap:raise ValueError('Room occupancy exceeds quote capacity')
            if allocation.get('quantity')!=1 or isinstance(allocation.get('quantity'),bool):raise ValueError('Each allocation is one room')
            if option.get('quoted_occupancy') is not None and guests!=option['quoted_occupancy']:raise ValueError('Per-occupancy quote mismatch')
            for target,source in (('capacity','capacity'),('room_type_code','room_type_code'),('unit_display_price','price'),('currency','currency'),('quote_unit','quote_unit'),('source_url','source_url'),('conditions','conditions')):
                if allocation.get(target)!=option.get(source):raise ValueError('Allocation differs from quote')
            if (allocation.get('currency'),allocation.get('quote_unit'))!=(combo.get('currency'),combo.get('quote_unit')):raise ValueError('Cannot mix currencies or quote units')
            amount=option.get('price')
            if isinstance(amount,bool) or not isinstance(amount,(int,float)) or not math.isfinite(amount) or amount<=0:raise ValueError('Invalid quote amount')
            total+=Decimal(str(amount));people+=guests
            key=option['room_type_code'];counts[key]=counts.get(key,0)+1
            limit=option.get('inventory_limit')
            if isinstance(limit,int) and not isinstance(limit,bool):limits[key]=min(limits.get(key,limit),limit)
        if people!=requirements['adults'] or combo.get('adults')!=people:raise ValueError('Combination must cover the entire party')
        if any(count>limits.get(key,99) for key,count in counts.items()):raise ValueError('Combination exceeds stated room inventory')
        expected=float(total.quantize(Decimal('.01')))
        if combo.get('display_price_sum')!=expected or isinstance(combo.get('display_price_sum'),bool):raise ValueError('Combination amount mismatch')
        if combo.get('pricing_basis')!='reference_quoted_unit_sum':raise ValueError('Invalid combination pricing basis')
        stay=expected if combo.get('quote_unit')=='room_night' and nights==1 else None
        if combo.get('stay_total')!=stay or isinstance(combo.get('stay_total'),bool):raise ValueError('Invalid stay total pricing scope')
        if combo.get('selected') is not False or combo.get('inventory_status')!='unverified':raise ValueError('Reference quotes do not confirm selection or stock')
