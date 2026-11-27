"""Bounded, optional public hotel-area forecast; never cultural evidence."""
import copy
import json
import math
import time
import threading
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, build_opener
from zoneinfo import ZoneInfo

HOST = 'https://api.open-meteo.com/v1/forecast'
FIELDS = {'weather_code': 'weather_code', 'temperature_2m_min': 'temp_min_c', 'temperature_2m_max': 'temp_max_c', 'precipitation_probability_max': 'precipitation_probability_pct', 'precipitation_sum': 'precipitation_mm', 'wind_speed_10m_max': 'wind_max_kmh'}
UNITS = dict(zip(FIELDS, ['wmo code', '°C', '°C', '%', 'mm', 'km/h']))
_CACHE = OrderedDict()
_CACHE_LOCK = threading.Lock()
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None

def _now(): return datetime.now(timezone.utc)
def _fetch(url):
    with build_opener(NoRedirect()).open(url, timeout=8) as response:
        raw = response.read(131073)
        if len(raw) > 131072: raise ValueError('oversized forecast')
        return json.loads(raw)

def get_weather(hotel_dict, requirements):
    basis = 'activity_date' if requirements.get('activity_date') else 'check_in' if requirements.get('check_in') else None
    selected = requirements.get(basis) if basis else None
    result = dict(status='missing_date', forecast_date=selected, date_basis=basis, timezone='Asia/Shanghai', location=None, fetched_at=None, source_name='Open-Meteo', source_url='https://open-meteo.com/en/docs', daily=None, advisory_codes=[])
    if not selected: return result
    try: target = date.fromisoformat(selected)
    except (ValueError, TypeError):
        result['status'] = 'unavailable'; return result
    now = _now()
    if not 0 <= (target - now.astimezone(ZoneInfo('Asia/Shanghai')).date()).days <= 15:
        result['status'] = 'out_of_range'; return result
    lat, lon = hotel_dict.get('latitude'), hotel_dict.get('longitude')
    if any(isinstance(x, bool) or not isinstance(x, (int,float)) or not math.isfinite(x) for x in (lat,lon)) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        result['status'] = 'invalid_location'; return result
    result['location'] = dict(latitude=lat, longitude=lon, basis='hotel_area')
    key = (lat,lon,selected,basis)
    with _CACHE_LOCK:
        if key in _CACHE and time.monotonic() - _CACHE[key][0] < 1800:
            _CACHE.move_to_end(key)
            return copy.deepcopy(_CACHE[key][1])
    params = dict(latitude=lat,longitude=lon,daily=','.join(FIELDS),forecast_days=16,timezone='Asia/Shanghai',temperature_unit='celsius',precipitation_unit='mm',wind_speed_unit='kmh')
    result['source_url'] = HOST + '?' + urlencode(params)
    try:
        payload = _fetch(result['source_url'])
        if payload['timezone'] != 'Asia/Shanghai' or payload['daily_units'] != dict(time='iso8601', **UNITS): raise ValueError('units/timezone')
        daily = payload['daily']; dates = daily['time']
        if not isinstance(dates,list) or dates.count(selected) != 1:
            result['status'] = 'no_data'; return result
        idx = dates.index(selected); values = {}
        for field, name in FIELDS.items():
            series = daily[field]
            if not isinstance(series,list) or len(series) != len(dates): raise ValueError('shape')
            value = series[idx]
            if value is not None:
                if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value): raise ValueError('number')
                if field == 'weather_code' and (value != int(value) or value not in {0,1,2,3,45,48,51,53,55,56,57,61,63,65,66,67,71,73,75,77,80,81,82,85,86,95,96,97,99}): raise ValueError('code')
                if name == 'precipitation_probability_pct' and not 0 <= value <= 100: raise ValueError('probability')
                if name in ('precipitation_mm','wind_max_kmh') and value < 0: raise ValueError('negative')
                if name == 'precipitation_mm' and value > 3000: raise ValueError('precipitation range')
                if name == 'wind_max_kmh' and value > 500: raise ValueError('wind range')
                if name.startswith('temp_') and not -100 <= value <= 70: raise ValueError('temperature')
            values[name] = int(value) if field == 'weather_code' and value is not None else value
        if all(v is None for v in values.values()):
            result['status']='no_data'; return result
        lo,hi=values['temp_min_c'],values['temp_max_c']
        if lo is not None and hi is not None and lo > hi: raise ValueError('temperature order')
        advice=['check_before_departure']
        if (values['precipitation_probability_pct'] or 0)>=50 or (values['precipitation_mm'] or 0)>0: advice.append('rain')
        if hi is not None and hi>=35: advice.append('heat')
        if lo is not None and lo<=5: advice.append('cold')
        if (values['wind_max_kmh'] or 0)>=40: advice.append('wind')
        if values['weather_code'] in (95,96,97,99): advice.append('storm')
        result.update(status='available',daily=values,advisory_codes=advice,fetched_at=now.isoformat())
        with _CACHE_LOCK:
            _CACHE[key]=(time.monotonic(),copy.deepcopy(result)); _CACHE.move_to_end(key)
            while len(_CACHE)>256: _CACHE.popitem(last=False)
    except Exception:
        result['status']='unavailable'
    return result

