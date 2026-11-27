"""Find or append a venue after a stop without regenerating the existing day."""
from copy import deepcopy
from datetime import datetime, timezone
from math import ceil
import re
from types import SimpleNamespace

from fastapi import HTTPException

from app.models import Venue
from app.retirement import retired_ids
from .bilingual import localize_evidence, resource_display
from .itinerary_schedule import MIN_VISIT
from .plan_a import build_plan_a
from .planner import distance
from .planner_retrieval import _direct, _metadata
from .planner_routing import get_followup_routes, localize_route_names
from .venue_scheduling import clock_minutes, venue_schedule


def wants_followup(message):
    if re.search(r'(?:替换|换掉|取消|不要).{0,12}(?:场馆|博物馆|站点|这一站)|\b(?:replace|remove)\b.{0,20}\b(?:stop|venue|museum)\b', message, re.I):
        return False
    return bool(re.search(
        r'再\s*(?:找|加|安排|推荐|逛|去|看看)|(?:找|安排|推荐|加).{0,8}(?:另一|第二|下一)(?:个|家|处|站)?'
        r'|(?:接着|随后|然后)\s*(?:去|逛|参观|安排|找)|(?:之后|以后|完后|结束后).{0,24}(?:周围|周边|附近|别的|其他)'
        r'|(?:顺路|附近|周边|周围).{0,14}(?:还有|有没有|其他|别的|再找|加一站)'
        r'|(?:还有|有没有).{0,10}(?:别的|其他).{0,8}(?:场馆|景点|地方|项目)'
        r'|(?:第二站|下一站).{0,8}(?:去哪|去哪里|找|安排|选择|推荐)'
        r'|\b(?:add|append|suggest|find)\b.{0,28}\b(?:another|next|second|nearby)\b'
        r'|\b(?:another|next|second)\s+(?:stop|venue|place|museum)\b',
        message, re.I,
    ))


def _anchor(proposal, message):
    rows = proposal['sections']['timeline']
    last = proposal['venues'][-1]['id']
    visits = [(index, row) for index, row in enumerate(rows)
              if row['to_id'] == last and row['type'] in ('visit', 'activity')]
    if not visits:
        return None
    # A named final activity can release a later generic visit at that same venue.
    # A later appointment or rest break stays in the preserved prefix.
    for index, row in reversed(visits):
        if row['type'] != 'activity':
            continue
        name = re.sub(r'(?:沉浸式导览|导览|体验|immersive tour|guided tour)$', '', row['label'], flags=re.I).strip()
        if len(name) >= 2 and name.casefold() in message.casefold() and all(
            later['type'] in ('visit', 'buffer', 'return') for later in rows[index + 1:]
        ):
            return index
    tail = visits[-1][0]
    for index, row in enumerate(rows[tail + 1:], tail + 1):
        if row['type'] in ('break', 'dining'):
            if row['to_id'] != last:
                return None
            tail = index
    return tail


def _catalogue(db, hotel, previous, proposal, depart, language):
    _, _, documents = _metadata()
    if not documents:
        return None
    existing = {venue['id'] for venue in proposal['venues']}
    excluded = existing | retired_ids()
    requirements = proposal['requirements']
    end = clock_minutes(requirements['start_time']) + requirements['duration_minutes']
    candidates = []
    for venue in db.query(Venue).filter(Venue.status == 1).all():
        if venue.id in excluded:
            continue
        facts = dict(id=venue.id, name=venue.name, address=venue.address,
                     latitude=venue.latitude, longitude=venue.longitude)
        schedule = venue_schedule(venue.id, requirements['activity_date'], language)
        windows = [(lo, hi) for lo, hi in schedule.windows or []
                   if min(hi, end) - max(lo, depart) >= MIN_VISIT
                   and schedule.can_enter(max(lo, depart))]
        if not windows:
            continue
        knowledge = [source for raw in documents
                     if raw.get('venue_id') == venue.id and raw.get('kind') == 'venue_culture'
                     and (source := _direct(raw, facts, 'local'))]
        if not knowledge:
            continue
        distance_hotel = distance(SimpleNamespace(**hotel), venue)
        distance_previous = distance(previous, venue)
        facts.update(distance_km=round(distance_hotel, 2), knowledge=knowledge[:3])
        candidates.append(dict(
            venue=facts, windows=windows, schedule=schedule, end=end,
            hotel_distance=distance_hotel, previous_distance=distance_previous,
            in_range=distance_hotel <= requirements['radius_km'],
        ))
    return sorted(candidates, key=lambda item: (item['previous_distance'], item['hotel_distance'], item['venue']['id']))


def _route_option(previous, candidate, proposal, depart):
    routing = get_followup_routes(previous, candidate['venue'], proposal['hotel'], proposal['requirements'])
    if routing['status'] != 'available':
        return 'unverified', None
    legs = routing['legs']
    travel = ceil(legs[0]['duration_seconds'] / 60)
    back = ceil(legs[1]['duration_seconds'] / 60) if len(legs) == 2 else 0
    for open_at, close_at in candidate['windows']:
        start = max(depart + travel, open_at)
        end = min(start + 60, close_at, candidate['end'] - back)
        if end - start >= MIN_VISIT and candidate['schedule'].can_enter(start):
            return 'available', dict(routing=routing, start=start, end=end, travel=travel, back=back)
    return 'does_not_fit', None


def _option(candidate, status, placement, language):
    venue = candidate['venue']
    display = resource_display('venue', venue['id'], venue['name'], venue['address'], language)
    return dict(
        **display, within_radius=candidate['in_range'], route_status=status,
        hotel_distance_km=round(candidate['hotel_distance'], 2),
        previous_distance_km=round(candidate['previous_distance'], 2),
        visit_start=_clock(placement['start']) if placement else None,
        visit_end=_clock(placement['end']) if placement else None,
    )


def _clock(minute):
    return f'{minute // 60:02d}:{minute % 60:02d}'


def _append(proposal, state, candidate, placement, index, version, language):
    rows = deepcopy(proposal['sections']['timeline'][:index + 1])
    requirements = proposal['requirements']
    day_start = clock_minutes(requirements['start_time'])
    cursor = rows[-1]['start_offset_minutes'] + rows[-1]['duration_minutes']
    previous = rows[-1]['to_id']
    venue = deepcopy(candidate['venue'])
    if language == 'en':
        venue.update(resource_display('venue', venue['id'], venue['name'], venue['address'], language))
        venue['knowledge'] = localize_evidence(venue['knowledge'], language)
    venue_id = venue['id']
    text = venue['knowledge'][0]['text']
    if len(text) > 1800 or language == 'en' and re.search(r'[\u4e00-\u9fff]', text):
        text = 'See the cited cultural information for this venue.' if language == 'en' else '可查看该场馆所列的文化资料。'
    source_ids = [doc['id'] for doc in venue['knowledge']]
    summary = proposal['sections']['summary']
    copy = dict(theme=summary['theme'], fit_reason=summary['fit_reason'], stop_cards=[dict(
        venue_id=venue_id, source_ids=source_ids, cultural_intro=text,
        recommendation_reason='Fits the remaining visit window.' if language == 'en' else '可安排在当天剩余的开放参观时段。',
        learning_takeaway='Explore the venue’s cultural background.' if language == 'en' else '了解场馆及相关文化背景。',
    )])

    def add(kind, label, origin, target, duration, sources, status='suggested'):
        nonlocal cursor
        rows.append(dict(step=len(rows) + 1, type=kind, label=label, from_id=origin, to_id=target,
                         start_offset_minutes=cursor, duration_minutes=duration, duration_status=status,
                         duration_range_minutes=None, basis_ids=sources))
        cursor += duration

    tail = localize_route_names(placement['routing'], language)
    count = len(proposal['venues'])
    routing = {**tail, 'legs': [*proposal['routing']['legs'][:count], *tail['legs']]}
    add('travel', 'Route reference' if language == 'en' else '查询时刻路线参考',
        previous, venue_id, placement['travel'], [f'ROUTE-{count+1}'], 'route_queried')
    wait = placement['start'] - day_start - cursor
    if wait > 0:
        add('buffer', 'Flexible buffer' if language == 'en' else '可调整缓冲', venue_id, venue_id, wait, [])
    visit = 'Explore the venue and its heritage (suggested)' if language == 'en' else '参观展馆，品味非遗文化（建议）'
    add('visit', f"{venue['name']} · {visit}", venue_id, venue_id, placement['end'] - placement['start'], source_ids)
    if requirements.get('end_anchor') == 'hotel':
        add('return', 'Return to hotel' if language == 'en' else '返回酒店', venue_id, proposal['hotel']['id'],
            placement['back'], [f'ROUTE-{count+2}'], 'route_queried')
    venues = [*proposal['venues'], venue]
    citations = [*proposal['citations'], *venue['knowledge']]
    extended = build_plan_a(
        requirements, proposal['hotel'], venues, proposal['hotel_price'], citations,
        copy, state.get('venue_retrieval', []), datetime.now(timezone.utc),
        version=version, language=language, weather=proposal.get('weather'),
        routing=routing, extension=(proposal, rows),
    )
    return {**state, 'proposal': extended, 'candidates': venues, 'citations': citations, 'routing': routing,
            'reply': 'Added the selected stop to the itinerary.' if language == 'en' else '已将所选场馆加入当天行程。'}


def revise_followup(db, state, body, version, language):
    state = deepcopy(state or {})
    state.pop('revision_notice', None)
    proposal = state.get('proposal')
    selected = getattr(body, 'followup_venue_id', None)
    old_search = state.get('followup_search') or {}
    if selected and selected not in {item['id'] for item in old_search.get('options', []) if item['route_status']=='available'}:
        raise HTTPException(409, 'Select an available venue from the current follow-up choices.')
    index = old_search.get('anchor_index') if selected else _anchor(proposal, body.message) if proposal else None
    result = dict(status='needs_plan', options=[])
    state['followup_search'] = result
    if not proposal or index is None or not proposal.get('routing') or proposal['routing']['status'] != 'available':
        return state
    if len(proposal['venues']) >= 3:
        result['status'] = 'stop_limit'
        return state
    anchor = proposal['sections']['timeline'][index]
    if anchor['start_offset_minutes'] is None or anchor['duration_minutes'] is None:
        return state
    from .theme_routes import route_venue
    previous = route_venue(db, anchor['to_id'])
    if not previous or previous.status != 1 or previous.id in retired_ids():
        return state
    start = proposal['requirements'].get('start_time')
    if not start or not proposal['requirements'].get('activity_date'):
        return state
    depart = clock_minutes(start) + anchor['start_offset_minutes'] + anchor['duration_minutes']
    previous_display = resource_display('venue', previous.id, previous.name, previous.address, language)
    result.update(status='no_in_range', anchor_index=index, anchor_name=previous_display['name'],
                  anchor_time=_clock(depart), radius_km=proposal['requirements']['radius_km'])
    candidates = _catalogue(db, proposal['hotel'], previous, proposal, depart, language)
    if candidates is None:
        result['status'] = 'catalogue_unavailable'
        return state
    origin = dict(id=previous.id, latitude=previous.latitude, longitude=previous.longitude)
    if selected:
        candidate = next((item for item in candidates if item['venue']['id'] == selected), None)
        if candidate:
            status, placement = _route_option(origin, candidate, proposal, depart)
            if status == 'available':
                state = _append(proposal, state, candidate, placement, index, version, language)
                state.pop('followup_search', None)
                return state
        result.update(status='selection_unavailable', options=[
            item for item in old_search['options'] if item['id'] != selected
        ])
        return state

    inside = [item for item in candidates if item['in_range']]
    outside = [item for item in candidates if not item['in_range']]
    for group in (inside, outside):
        # Check a short list in ascending distance order. Unknown routes remain
        # clearly marked suggestions and cannot be inserted into the plan.
        for candidate in group[:3]:
            status, placement = _route_option(origin, candidate, proposal, depart)
            if status != 'does_not_fit':
                result['options'].append(_option(candidate, status, placement, language))
        if group is inside and any(item['route_status']=='available' for item in result['options']):
            result['status'] = 'found_in_range'
            break
        if group is inside and (len(inside) > 3 or any(item['route_status']=='unverified' for item in result['options'])):
            result['status'] = 'in_range_unverified'
    verified = [item for item in result['options'] if item['route_status'] == 'available']
    if verified:
        result['options'] = verified
    return state
