"""Program-owned visitor-facing wording; no model-generated dates or costs."""
import re
from datetime import date

def plan_title(requirements, language='zh', theme=''):
    def display(value, year=False):
        try:
            d=date.fromisoformat(value)
            return (f'{d.year}.' if year else '')+f'{d.month}.{d.day}'
        except (ValueError,TypeError):return ''
    start=requirements.get('check_in');end=requirements.get('check_out')
    cross=bool(start and end and start[:4]!=end[:4])
    dates='-'.join(filter(None,[display(start,cross),display(end,cross)]))
    interests=requirements.get('interests') or []
    interests=list(interests) if isinstance(interests,list) else [interests]
    interests += [i for day in requirements.get('days',[]) for i in (day.get('interests') or []) if isinstance(i,str)]
    labels=[]
    for item in interests:
        for label in re.split(r'[,，、;；/]+',str(item)):
            label=re.sub(r'\s+',' ',label).strip()
            if label and label.casefold() not in {s.casefold() for s in labels}:labels.append(label)
    topic=(', '.join(labels) if language=='en' else '、'.join(labels)) or theme or ('Cultural discovery' if language=='en' else '文化探索')
    return f'{dates} {topic} | Heritage travel plan'.strip() if language=='en' else f'{dates}{topic}非遗旅行策划书'

def departure_checks(venues,requirements,language='zh'):
    from app.venue_operations import public_information
    en=language=='en'
    checks=[
        'Before departure, recheck opening, reservations and any required charges with each venue; contact the venue yourself about unclear details.' if en else '出发前核对各馆开放、预约与必付费用；不明事项请亲自联系场馆核查。',
        'Refresh navigation and check service hours, transfers and walking connections.' if en else '临行刷新导航，核对运营时段、换乘及步行衔接。',
        'Confirm room allocation, availability and the final hotel charge.' if en else '确认酒店房型组合、库存与最终结算价。']
    for venue in venues:
        info=public_information(venue['id'],language,requirements.get('activity_date'))
        if info and info.get('schedule_note'):checks.append(venue['name']+': '+info['schedule_note'])
        if info and info.get('projects'):checks.append(venue['name']+' · '+info['admission']['summary'])
        if info and info.get('booking_rules'):checks.append(venue['name']+' · '+info['activities']['summary'])
    missing=[label for field,label in [('activity_date','activity date' if en else '活动日期'),('start_time','departure time' if en else '出发时刻'),('travel_mode','travel mode' if en else '出行方式'),('end_anchor','end point' if en else '活动终点')] if not requirements.get(field) or requirements.get(field)=='unknown']
    if missing:checks.append(('Complete your trip details: '+', '.join(missing)+'.') if en else '请补充行程信息：'+'、'.join(missing)+'。')
    return list(dict.fromkeys(checks))

def alternative(language='zh'):
    return ('If a venue is closed or the weather disrupts travel, shorten the route or reschedule. Confirm another venue’s opening and availability before substituting it; classes and performances are not guaranteed.' if language=='en' else '遇闭馆或天气影响，可缩短线路或改期；更换场馆前先确认其开放与接待，不临时承诺课程或演出。')
