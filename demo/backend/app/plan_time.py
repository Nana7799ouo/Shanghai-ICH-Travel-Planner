"""Plan timestamps are UTC; date filters represent Beijing calendar days."""
from datetime import datetime,date,time,timedelta,timezone
from fastapi import HTTPException
BEIJING=timezone(timedelta(hours=8))
def utc_iso(value):
    if value is None:return None
    stamp=datetime.fromisoformat(value.replace('Z','+00:00')) if isinstance(value,str) else value
    if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc).isoformat(timespec='microseconds')
def date_bounds(start_date,end_date):
    def parse(value):
        if value is None:return None
        try:
            day=date.fromisoformat(value)
            if day.isoformat()!=value:raise ValueError('date format')
            return day
        except (ValueError,TypeError):raise HTTPException(422,'日期需为YYYY-MM-DD')
    start,end=parse(start_date),parse(end_date)
    if start and end and start>end:raise HTTPException(422,'开始日期不能晚于结束日期')
    try:
        lower=datetime.combine(start,time.min,BEIJING) if start else None
        upper=datetime.combine(end+timedelta(days=1),time.min,BEIJING) if end else None
        return utc_iso(lower),utc_iso(upper)
    except (OverflowError,ValueError):raise HTTPException(422,'日期超出支持范围')
